#!/usr/bin/env python3
"""
最终清理：删除所有JSON字段并验证完全结构化
"""
import pymysql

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

def check_json_columns():
    """检查JSON字段"""
    conn = get_connection()
    if not conn:
        return []
    
    try:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT COLUMN_NAME, DATA_TYPE 
            FROM INFORMATION_SCHEMA.COLUMNS 
            WHERE TABLE_SCHEMA = DATABASE() 
            AND TABLE_NAME = 'protein' 
            AND DATA_TYPE = 'json'
        """)
        json_columns = cursor.fetchall()
        cursor.close()
        return json_columns
    except Exception as e:
        print(f"❌ 检查JSON字段失败: {e}")
        return []
    finally:
        conn.close()

def drop_all_json_columns():
    """删除所有JSON字段"""
    conn = get_connection()
    if not conn:
        return False
    
    try:
        cursor = conn.cursor()
        
        # 检查当前JSON字段
        json_columns = check_json_columns()
        if not json_columns:
            print("✅ protein表中已无JSON字段")
            return True
        
        print("🗑️  发现以下JSON字段:")
        for col_name, data_type in json_columns:
            print(f"   - {col_name} ({data_type})")
        
        # 删除所有JSON字段
        print("正在删除所有JSON字段...")
        
        # 构建ALTER语句，删除所有JSON字段
        drop_columns_sql = []
        for col_name, _ in json_columns:
            drop_columns_sql.append(f"DROP COLUMN {col_name}")
        
        if drop_columns_sql:
            alter_sql = f"ALTER TABLE protein {', '.join(drop_columns_sql)}"
            cursor.execute(alter_sql)
            conn.commit()
            print("✅ 成功删除所有JSON字段")
        else:
            print("⚠️  无需删除字段")
        
        # 验证删除结果
        remaining_json = check_json_columns()
        if len(remaining_json) == 0:
            print("✅ 验证通过: protein表中已无JSON字段")
        else:
            print("⚠️  警告: 仍有JSON字段存在")
            for col in remaining_json:
                print(f"   - {col[0]}")
        
        cursor.close()
        return True
        
    except Exception as e:
        print(f"❌ 删除JSON字段失败: {e}")
        conn.rollback()
        return False
    finally:
        conn.close()

def get_database_stats():
    """获取数据库统计"""
    conn = get_connection()
    if not conn:
        return
    
    try:
        cursor = conn.cursor()
        
        # 统计各表记录数
        tables = [
            ('protein', '蛋白质基本信息'),
            ('protein_comment', '注释'),
            ('protein_feature', '特征'),
            ('protein_reference', '参考文献'),
            ('protein_keyword', '关键词'),
            ('protein_cross_reference', '交叉引用'),
            ('protein_go_term', 'GO术语'),
            ('protein_secondary_accession', '二级accession'),
            ('protein_lineage', '分类谱系'),
            ('interpro_entry', 'InterPro条目'),
            ('protein_interpro_mapping', 'InterPro映射'),
            ('similar_protein_simple', '相似蛋白质'),
            ('protein_sequence', '蛋白质序列')
        ]
        
        print("\n📊 数据库最终统计:")
        total_records = 0
        for table, desc in tables:
            try:
                cursor.execute(f"SELECT COUNT(*) FROM {table}")
                count = cursor.fetchone()[0]
                total_records += count
                print(f"   {desc:25} {count:>10,} 条记录")
            except:
                print(f"   {desc:25} {'表不存在':>10}")
        
        print(f"   {'总计':25} {total_records:>10,} 条记录")
        
        # 检查protein表结构
        cursor.execute("DESCRIBE protein")
        columns = cursor.fetchall()
        
        print(f"\n🔍 protein表最终结构 (共{len(columns)}个字段):")
        json_count = 0
        for col in columns:
            col_name, col_type = col[0], col[1]
            if 'json' in col_type.lower():
                json_count += 1
                print(f"   ⚠️  {col_name:25} {col_type}")
            else:
                print(f"   ✅ {col_name:25} {col_type}")
        
        if json_count == 0:
            print(f"\n🎉 优化完成: protein表已完全结构化，无JSON字段！")
            print(f"   - 总表数: {len(tables)} 个")
            print(f"   - 总记录数: {total_records:,} 条")
            print(f"   - protein表字段数: {len(columns)} 个")
            print(f"   - JSON字段数: {json_count} 个")
        else:
            print(f"\n⚠️  警告: protein表中仍有 {json_count} 个JSON字段")
        
        cursor.close()
        
    except Exception as e:
        print(f"❌ 获取统计失败: {e}")
    finally:
        conn.close()

def main():
    print("=" * 80)
    print("数据库最终优化清理")
    print("=" * 80)
    
    print("\n步骤1: 检查当前JSON字段状态...")
    json_columns = check_json_columns()
    if json_columns:
        print(f"发现 {len(json_columns)} 个JSON字段:")
        for col_name, data_type in json_columns:
            print(f"  - {col_name} ({data_type})")
    else:
        print("✅ 无JSON字段")
    
    print("\n步骤2: 删除所有JSON字段...")
    if drop_all_json_columns():
        print("\n步骤3: 验证优化结果...")
        get_database_stats()
    else:
        print("❌ 删除失败")

if __name__ == "__main__":
    main()
