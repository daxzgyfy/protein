#!/usr/bin/env python3
"""
迁移脚本：将现有数据库中的JSON数据提取到优化的结构化表中
注意：需要先执行schema_optimized.sql创建新表结构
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

def migrate_uniprot_data(conn, accession, uniprot_json):
    """迁移UniProt JSON数据到结构化表"""
    if not uniprot_json:
        return False
    
    try:
        cursor = conn.cursor()
        data = json.loads(uniprot_json) if isinstance(uniprot_json, str) else uniprot_json
        
        # 1. 迁移注释 (comments)
        if 'comments' in data:
            for comment in data['comments']:
                comment_type = comment.get('commentType')
                texts = comment.get('texts', [])
                
                if texts:
                    # 合并所有文本
                    comment_text = ' '.join([t.get('value', '') for t in texts if t.get('value')])
                    
                    if comment_text:
                        sql = """
                        INSERT INTO protein_comment (accession, comment_type, comment_text)
                        VALUES (%s, %s, %s)
                        """
                        cursor.execute(sql, (accession, comment_type, comment_text))
        
        # 2. 迁移特征 (features)
        if 'features' in data:
            for feature in data['features']:
                feature_type = feature.get('type')
                location = feature.get('location', {})
                start = location.get('start', {}).get('value') if location else None
                end = location.get('end', {}).get('value') if location else None
                description = feature.get('description')
                feature_id = feature.get('featureId')
                
                ligand_info = feature.get('ligand', {})
                ligand_name = ligand_info.get('name')
                ligand_id = ligand_info.get('id')
                
                sql = """
                INSERT INTO protein_feature 
                (accession, feature_type, start_position, end_position, 
                 description, feature_id, ligand_name, ligand_id)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                """
                cursor.execute(sql, (accession, feature_type, start, end, 
                                   description, feature_id, ligand_name, ligand_id))
        
        # 3. 迁移参考文献 (references)
        if 'references' in data:
            for ref in data['references']:
                ref_number = ref.get('referenceNumber')
                citation = ref.get('citation', {})
                citation_id = citation.get('id')
                citation_type = citation.get('citationType')
                title = citation.get('title')
                authors = ', '.join(citation.get('authors', [])) if citation.get('authors') else None
                journal = citation.get('journal')
                volume = citation.get('volume')
                first_page = citation.get('firstPage')
                last_page = citation.get('lastPage')
                pub_date = citation.get('publicationDate')
                
                # 提取PubMed和DOI
                pubmed_id = None
                doi = None
                if 'citationCrossReferences' in citation:
                    for cross_ref in citation['citationCrossReferences']:
                        if cross_ref.get('database') == 'PubMed':
                            pubmed_id = cross_ref.get('id')
                        elif cross_ref.get('database') == 'DOI':
                            doi = cross_ref.get('id')
                
                sql = """
                INSERT INTO protein_reference 
                (accession, reference_number, citation_id, citation_type, title,
                 authors, journal, volume, first_page, last_page, publication_date,
                 pubmed_id, doi)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """
                cursor.execute(sql, (accession, ref_number, citation_id, citation_type, title,
                                   authors, journal, volume, first_page, last_page, pub_date,
                                   pubmed_id, doi))
        
        # 4. 迁移关键词 (keywords)
        if 'keywords' in data:
            for keyword in data['keywords']:
                keyword_id = keyword.get('id')
                keyword_name = keyword.get('name')
                keyword_category = keyword.get('category')
                
                sql = """
                INSERT INTO protein_keyword (accession, keyword_id, keyword_name, keyword_category)
                VALUES (%s, %s, %s, %s)
                """
                cursor.execute(sql, (accession, keyword_id, keyword_name, keyword_category))
        
        # 5. 迁移交叉引用 (uniProtKBCrossReferences)
        if 'uniProtKBCrossReferences' in data:
            for cross_ref in data['uniProtKBCrossReferences']:
                database_name = cross_ref.get('database')
                database_id = cross_ref.get('id')
                
                # 提取描述信息
                description_parts = []
                properties = cross_ref.get('properties', [])
                for prop in properties:
                    description_parts.append(f"{prop.get('key')}: {prop.get('value')}")
                description = '; '.join(description_parts) if description_parts else None
                
                sql = """
                INSERT INTO protein_cross_reference (accession, database_name, database_id, description)
                VALUES (%s, %s, %s, %s)
                """
                cursor.execute(sql, (accession, database_name, database_id, description))
        
        cursor.close()
        print(f"  ✅ 迁移UniProt数据: {accession}")
        return True
        
    except Exception as e:
        print(f"  ❌ 迁移UniProt数据失败 {accession}: {e}")
        return False

def migrate_interpro_data(conn, accession, interpro_json):
    """迁移InterPro JSON数据到结构化表"""
    if not interpro_json:
        return False
    
    try:
        cursor = conn.cursor()
        data = json.loads(interpro_json) if isinstance(interpro_json, str) else interpro_json
        
        # 迁移GO术语 (metadata.go_terms)
        metadata = data.get('metadata', {})
        go_terms = metadata.get('go_terms', [])
        
        for go_term in go_terms:
            go_id = go_term.get('identifier')
            go_name = go_term.get('name')
            category = go_term.get('category', {})
            go_category = category.get('code')  # F, P, C
            
            sql = """
            INSERT INTO protein_go_term (accession, go_id, go_name, go_category, source)
            VALUES (%s, %s, %s, %s, 'InterPro')
            """
            cursor.execute(sql, (accession, go_id, go_name, go_category))
        
        cursor.close()
        print(f"  ✅ 迁移InterPro数据: {accession}")
        return True
        
    except Exception as e:
        print(f"  ❌ 迁移InterPro数据失败 {accession}: {e}")
        return False

def migrate_all_proteins():
    """迁移所有蛋白质的JSON数据"""
    print("🚀 开始迁移JSON数据到结构化表...")
    
    conn = get_connection()
    if not conn:
        return False
    
    try:
        # 检查新表是否存在
        required_tables = [
            'protein_comment', 'protein_feature', 'protein_reference',
            'protein_keyword', 'protein_cross_reference', 'protein_go_term'
        ]
        
        for table in required_tables:
            if not check_table_exists(conn, table):
                print(f"❌ 表不存在: {table}，请先执行schema_optimized.sql")
                return False
        
        # 获取所有有JSON数据的蛋白质
        cursor = conn.cursor()
        cursor.execute("""
            SELECT accession, uniprot_data, interpro_data 
            FROM protein 
            WHERE uniprot_data IS NOT NULL OR interpro_data IS NOT NULL
        """)
        proteins = cursor.fetchall()
        cursor.close()
        
        print(f"📊 发现 {len(proteins)} 个有JSON数据的蛋白质")
        
        migrated_count = 0
        for accession, uniprot_data, interpro_data in proteins:
            print(f"\n📋 处理蛋白质: {accession}")
            
            success_uniprot = True
            success_interpro = True
            
            # 迁移UniProt数据
            if uniprot_data:
                success_uniprot = migrate_uniprot_data(conn, accession, uniprot_data)
            
            # 迁移InterPro数据
            if interpro_data:
                success_interpro = migrate_interpro_data(conn, accession, interpro_data)
            
            if success_uniprot or success_interpro:
                migrated_count += 1
            
            # 提交每个蛋白质的更改
            conn.commit()
        
        print(f"\n✅ 迁移完成")
        print(f"   成功迁移: {migrated_count}/{len(proteins)} 个蛋白质")
        
        # 显示统计信息
        cursor = conn.cursor()
        tables = [
            ('protein_comment', '注释'),
            ('protein_feature', '特征'),
            ('protein_reference', '参考文献'),
            ('protein_keyword', '关键词'),
            ('protein_cross_reference', '交叉引用'),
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

def drop_json_columns():
    """删除JSON字段（在数据迁移完成后执行）"""
    print("🗑️  准备删除JSON字段...")
    
    conn = get_connection()
    if not conn:
        return False
    
    try:
        cursor = conn.cursor()
        
        # 检查新表是否有数据
        cursor.execute("SELECT COUNT(*) FROM protein_comment")
        comment_count = cursor.fetchone()[0]
        
        if comment_count == 0:
            print("⚠️  新表中无数据，建议先迁移数据再删除JSON字段")
            response = input("是否继续删除JSON字段？(y/N): ")
            if response.lower() != 'y':
                print("取消操作")
                return False
        
        # 删除JSON字段
        print("正在删除JSON字段...")
        cursor.execute("""
            ALTER TABLE protein 
            DROP COLUMN uniprot_data, 
            DROP COLUMN interpro_data
        """)
        
        conn.commit()
        print("✅ 成功删除JSON字段")
        
        # 验证表结构
        cursor.execute("DESCRIBE protein")
        columns = cursor.fetchall()
        json_columns = [col for col in columns if 'json' in col[1].lower()]
        
        if len(json_columns) == 0:
            print("✅ 验证通过: protein表中已无JSON字段")
        else:
            print("⚠️  警告: protein表中仍有JSON字段")
        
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
    print("数据库优化迁移工具")
    print("=" * 80)
    
    print("\n请选择操作:")
    print("1. 迁移JSON数据到结构化表")
    print("2. 删除JSON字段（迁移完成后）")
    print("3. 查看迁移统计")
    print("4. 退出")
    
    choice = input("\n请输入选择 (1-4): ")
    
    if choice == '1':
        migrate_all_proteins()
    elif choice == '2':
        drop_json_columns()
    elif choice == '3':
        show_migration_stats()
    elif choice == '4':
        print("退出程序")
        return
    else:
        print("无效选择")

def show_migration_stats():
    """显示迁移统计"""
    conn = get_connection()
    if not conn:
        return
    
    try:
        cursor = conn.cursor()
        
        # 蛋白质总数
        cursor.execute("SELECT COUNT(*) FROM protein")
        protein_count = cursor.fetchone()[0]
        
        # 有JSON数据的蛋白质数
        cursor.execute("SELECT COUNT(*) FROM protein WHERE uniprot_data IS NOT NULL")
        with_uniprot = cursor.fetchone()[0]
        
        cursor.execute("SELECT COUNT(*) FROM protein WHERE interpro_data IS NOT NULL")
        with_interpro = cursor.fetchone()[0]
        
        # 新表数据统计
        tables = [
            ('protein_comment', '注释'),
            ('protein_feature', '特征'),
            ('protein_reference', '参考文献'),
            ('protein_keyword', '关键词'),
            ('protein_cross_reference', '交叉引用'),
            ('protein_go_term', 'GO术语')
        ]
        
        print(f"\n📊 迁移统计:")
        print(f"   蛋白质总数: {protein_count}")
        print(f"   有UniProt JSON数据的蛋白质: {with_uniprot}")
        print(f"   有InterPro JSON数据的蛋白质: {with_interpro}")
        
        print(f"\n   新表数据量:")
        for table, desc in tables:
            if check_table_exists(conn, table):
                cursor.execute(f"SELECT COUNT(*) FROM {table}")
                count = cursor.fetchone()[0]
                print(f"     {desc}: {count:,}")
            else:
                print(f"     {desc}: 表不存在")
        
        # 检查是否有JSON字段
        cursor.execute("""
            SELECT COLUMN_NAME, DATA_TYPE 
            FROM INFORMATION_SCHEMA.COLUMNS 
            WHERE TABLE_SCHEMA = DATABASE() 
            AND TABLE_NAME = 'protein' 
            AND DATA_TYPE = 'json'
        """)
        json_columns = cursor.fetchall()
        
        if json_columns:
            print(f"\n⚠️  protein表中仍有JSON字段:")
            for col_name, data_type in json_columns:
                print(f"     {col_name} ({data_type})")
        else:
            print(f"\n✅ protein表中已无JSON字段")
        
        cursor.close()
        
    except Exception as e:
        print(f"❌ 获取统计失败: {e}")
    finally:
        conn.close()

if __name__ == "__main__":
    main()
