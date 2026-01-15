#!/usr/bin/env python3
"""
迁移剩余的JSON字段：secondary_accessions、lineage、go_terms
"""
import os
import json
import pymysql
from datetime import datetime

DB_CONFIG = {
    "host": "localhost",
    "user": "root",
    "password": "123456",
    "database": "protein_new",
    "charset": "utf8mb4"
}

def get_connection():
    """获取数据库连接"""
    try:
        conn = pymysql.connect(**DB_CONFIG)
        return conn
    except Exception as e:
        print(f"❌ 数据库连接失败: {e}")
        return None

def check_table_exists(conn, table_name):
    """检查表是否存在"""
    cursor = conn.cursor()
    cursor.execute(f"""
        SELECT COUNT(*) 
        FROM information_schema.tables 
        WHERE table_schema = DATABASE() 
        AND table_name = '{table_name}'
    """)
    exists = cursor.fetchone()[0] > 0
    cursor.close()
    return exists

def migrate_secondary_accessions(conn, accession, json_data):
    """迁移二级accession列表"""
    if not json_data:
        return 0
    
    try:
        data = json.loads(json_data) if isinstance(json_data, str) else json_data
        if not isinstance(data, list):
            return 0
        
        cursor = conn.cursor()
        inserted = 0
        for idx, secondary_acc in enumerate(data):
            if secondary_acc:
                sql = """
                INSERT INTO protein_secondary_accession 
                (accession, secondary_accession, order_index)
                VALUES (%s, %s, %s)
                ON DUPLICATE KEY UPDATE order_index = VALUES(order_index)
                """
                cursor.execute(sql, (accession, secondary_acc, idx))
                inserted += 1
        
        cursor.close()
        return inserted
        
    except Exception as e:
        print(f"  ❌ 迁移二级accession失败 {accession}: {e}")
        return 0

def migrate_lineage(conn, accession, json_data):
    """迁移分类谱系"""
    if not json_data:
        return 0
    
    try:
        data = json.loads(json_data) if isinstance(json_data, str) else json_data
        if not isinstance(data, list):
            return 0
        
        cursor = conn.cursor()
        inserted = 0
        for idx, taxon_name in enumerate(data):
            if taxon_name:
                # 尝试推断分类等级（基于常见的分类等级）
                taxon_rank = None
                lower_name = taxon_name.lower()
                if 'kingdom' in lower_name or '界' in lower_name:
                    taxon_rank = 'kingdom'
                elif 'phylum' in lower_name or '门' in lower_name:
                    taxon_rank = 'phylum'
                elif 'class' in lower_name or '纲' in lower_name:
                    taxon_rank = 'class'
                elif 'order' in lower_name or '目' in lower_name:
                    taxon_rank = 'order'
                elif 'family' in lower_name or '科' in lower_name:
                    taxon_rank = 'family'
                elif 'genus' in lower_name or '属' in lower_name:
                    taxon_rank = 'genus'
                elif 'species' in lower_name or '种' in lower_name:
                    taxon_rank = 'species'
                
                sql = """
                INSERT INTO protein_lineage 
                (accession, taxon_name, taxon_rank, order_index)
                VALUES (%s, %s, %s, %s)
                ON DUPLICATE KEY UPDATE taxon_rank = VALUES(taxon_rank), order_index = VALUES(order_index)
                """
                cursor.execute(sql, (accession, taxon_name, taxon_rank, idx))
                inserted += 1
        
        cursor.close()
        return inserted
        
    except Exception as e:
        print(f"  ❌ 迁移分类谱系失败 {accession}: {e}")
        return 0

def migrate_go_terms(conn, accession, json_data):
    """迁移GO术语（从protein表的go_terms字段）"""
    if not json_data:
        return 0
    
    try:
        data = json.loads(json_data) if isinstance(json_data, str) else json_data
        if not isinstance(data, list):
            return 0
        
        cursor = conn.cursor()
        inserted = 0
        
        for go_term in data:
            # 假设GO术语格式为 {"id": "GO:0008150", "name": "biological_process", "category": "P"}
            go_id = go_term.get('id') if isinstance(go_term, dict) else str(go_term)
            go_name = go_term.get('name', '') if isinstance(go_term, dict) else ''
            go_category = go_term.get('category', '') if isinstance(go_term, dict) else ''
            
            if go_id and go_id.startswith('GO:'):
                sql = """
                INSERT INTO protein_go_term (accession, go_id, go_name, go_category, source)
                VALUES (%s, %s, %s, %s, 'UniProt')
                ON DUPLICATE KEY UPDATE 
                    go_name = VALUES(go_name),
                    go_category = VALUES(go_category),
                    source = VALUES(source)
                """
                cursor.execute(sql, (accession, go_id, go_name, go_category))
                inserted += 1
        
        cursor.close()
        return inserted
        
    except Exception as e:
        print(f"  ❌ 迁移GO术语失败 {accession}: {e}")
        return 0

def create_missing_tables():
    """创建缺失的表"""
    conn = get_connection()
    if not conn:
        return False
    
    try:
        cursor = conn.cursor()
        
        # 创建protein_secondary_accession表
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS `protein_secondary_accession` (
              `id` bigint NOT NULL AUTO_INCREMENT,
              `accession` varchar(20) COLLATE utf8mb4_unicode_ci NOT NULL,
              `secondary_accession` varchar(20) COLLATE utf8mb4_unicode_ci NOT NULL,
              `order_index` int DEFAULT NULL,
              `created_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP,
              PRIMARY KEY (`id`),
              UNIQUE KEY `uk_accession_secondary` (`accession`, `secondary_accession`),
              KEY `idx_accession` (`accession`),
              KEY `idx_secondary_accession` (`secondary_accession`),
              CONSTRAINT `protein_secondary_accession_ibfk_1` FOREIGN KEY (`accession`) REFERENCES `protein` (`accession`) ON DELETE CASCADE
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        """)
        
        # 创建protein_lineage表
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS `protein_lineage` (
              `id` bigint NOT NULL AUTO_INCREMENT,
              `accession` varchar(20) COLLATE utf8mb4_unicode_ci NOT NULL,
              `taxon_name` varchar(255) COLLATE utf8mb4_unicode_ci NOT NULL,
              `taxon_rank` varchar(50) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
              `order_index` int DEFAULT NULL,
              `created_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP,
              PRIMARY KEY (`id`),
              KEY `idx_accession` (`accession`),
              KEY `idx_taxon_name` (`taxon_name`),
              CONSTRAINT `protein_lineage_ibfk_1` FOREIGN KEY (`accession`) REFERENCES `protein` (`accession`) ON DELETE CASCADE
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        """)
        
        conn.commit()
        print("✅ 创建缺失的表结构")
        cursor.close()
        return True
        
    except Exception as e:
        print(f"❌ 创建表失败: {e}")
        conn.rollback()
        return False
    finally:
        conn.close()

def migrate_all_remaining_json():
    """迁移所有剩余的JSON字段"""
    print("🚀 开始迁移剩余的JSON字段...")
    
    # 首先创建缺失的表
    if not create_missing_tables():
        return False
    
    conn = get_connection()
    if not conn:
        return False
    
    try:
        # 获取所有有JSON数据的蛋白质
        cursor = conn.cursor()
        cursor.execute("""
            SELECT accession, secondary_accessions, lineage, go_terms
            FROM protein 
            WHERE secondary_accessions IS NOT NULL 
               OR lineage IS NOT NULL 
               OR go_terms IS NOT NULL
        """)
        proteins = cursor.fetchall()
        cursor.close()
        
        print(f"📊 发现 {len(proteins)} 个有剩余JSON数据的蛋白质")
        
        total_secondary = 0
        total_lineage = 0
        total_go = 0
        
        for accession, secondary_accessions, lineage, go_terms in proteins:
            print(f"\n📋 处理蛋白质: {accession}")
            
            # 迁移二级accession
            if secondary_accessions:
                count = migrate_secondary_accessions(conn, accession, secondary_accessions)
                total_secondary += count
                if count > 0:
                    print(f"  ✅ 迁移 {count} 个二级accession")
            
            # 迁移分类谱系
            if lineage:
                count = migrate_lineage(conn, accession, lineage)
                total_lineage += count
                if count > 0:
                    print(f"  ✅ 迁移 {count} 个分类谱系")
            
            # 迁移GO术语
            if go_terms:
                count = migrate_go_terms(conn, accession, go_terms)
                total_go += count
                if count > 0:
                    print(f"  ✅ 迁移 {count} 个GO术语")
            
            conn.commit()
        
        print(f"\n✅ 迁移完成")
        print(f"   二级accession: {total_secondary} 条记录")
        print(f"   分类谱系: {total_lineage} 条记录")
        print(f"   GO术语: {total_go} 条记录")
        
        # 显示统计信息
        cursor = conn.cursor()
        tables = [
            ('protein_secondary_accession', '二级accession'),
            ('protein_lineage', '分类谱系'),
            ('protein_go_term', 'GO术语')
        ]
        
        print(f"\n📊 迁移后统计:")
        for table, desc in tables:
            cursor.execute(f"SELECT COUNT(*) FROM {table}")
            count = cursor.fetchone()[0]
            print(f"   {desc}: {count:,} 条记录")
        
        cursor.close()
        return True
        
    except Exception as e:
        print(f"❌ 迁移过程出错: {e}")
        conn.rollback()
        return False
    finally:
        conn.close()

def drop_remaining_json_columns():
    """删除剩余的JSON字段"""
    conn = get_connection()
    if not conn:
        return False
    
    try:
        cursor = conn.cursor()
        
        # 检查新表是否有数据
        cursor.execute("SELECT COUNT(*) FROM protein_secondary_accession")
        secondary_count = cursor.fetchone()[0]
        
        cursor.execute("SELECT COUNT(*) FROM protein_lineage")
        lineage_count = cursor.fetchone()[0]
        
        if secondary_count == 0 and lineage_count == 0:
            print("⚠️  新表中无数据，建议先迁移数据再删除JSON字段")
            return False
        
        # 删除JSON字段
        print("正在删除剩余的JSON字段...")
        cursor.execute("""
            ALTER TABLE protein 
            DROP COLUMN secondary_accessions, 
            DROP COLUMN lineage,
            DROP COLUMN go_terms
        """)
        
        conn.commit()
        print("✅ 成功删除剩余的JSON字段")
        
        # 验证表结构
        cursor.execute("DESCRIBE protein")
        columns = cursor.fetchall()
        json_columns = [col for col in columns if 'json' in col[1].lower()]
        
        if len(json_columns) == 0:
            print("✅ 验证通过: protein表中已无JSON字段")
        else:
            print("⚠️  警告: protein表中仍有JSON字段")
            for col in json_columns:
                print(f"   - {col[0]}")
        
        cursor.close()
        return True
        
    except Exception as e:
        print(f"❌ 删除JSON字段失败: {e}")
        conn.rollback()
        return False
    finally:
        conn.close()

def main():
    print("=" * 80)
    print("剩余JSON字段迁移工具")
    print("=" * 80)
    
    print("\n1. 迁移剩余的JSON字段")
    print("2. 删除剩余的JSON字段")
    print("3. 查看当前状态")
    print("4. 退出")
    
    choice = input("\n请输入选择 (1-4): ")
    
    if choice == '1':
        migrate_all_remaining_json()
    elif choice == '2':
        drop_remaining_json_columns()
    elif choice == '3':
        show_current_status()
    elif choice == '4':
        print("退出程序")
        return
    else:
        print("无效选择")

def show_current_status():
    """显示当前状态"""
    conn = get_connection()
    if not conn:
        return
    
    try:
        cursor = conn.cursor()
        
        # 检查JSON字段
        cursor.execute("""
            SELECT COLUMN_NAME, DATA_TYPE 
            FROM INFORMATION_SCHEMA.COLUMNS 
            WHERE TABLE_SCHEMA = DATABASE() 
            AND TABLE_NAME = 'protein' 
            AND DATA_TYPE = 'json'
        """)
        json_columns = cursor.fetchall()
        
        print(f"\n🔍 protein表中JSON字段状态:")
        if json_columns:
            for col_name, data_type in json_columns:
                print(f"   ⚠️  {col_name} ({data_type})")
        else:
            print("   ✅ 无JSON字段")
        
        # 检查新表数据
        tables = [
            ('protein_secondary_accession', '二级accession'),
            ('protein_lineage', '分类谱系'),
            ('protein_go_term', 'GO术语')
        ]
        
        print(f"\n📊 新表数据量:")
        for table, desc in tables:
            cursor.execute(f"SELECT COUNT(*) FROM {table}")
            count = cursor.fetchone()[0]
            print(f"   {desc}: {count:,} 条记录")
        
        cursor.close()
        
    except Exception as e:
        print(f"❌ 获取状态失败: {e}")
    finally:
        conn.close()

if __name__ == "__main__":
    main()
