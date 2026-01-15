#!/usr/bin/env python3
"""
删除JSON字段并验证优化结果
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

def drop_json_columns():
    """删除JSON字段"""
    conn = get_connection()
    if not conn:
        return False
    
    try:
        cursor = conn.cursor()
        
        # 检查JSON字段是否存在
        cursor.execute("""
            SELECT COLUMN_NAME, DATA_TYPE 
            FROM INFORMATION_SCHEMA.COLUMNS 
            WHERE TABLE_SCHEMA = DATABASE() 
            AND TABLE_NAME = 'protein' 
            AND DATA_TYPE = 'json'
        """)
        json_columns = cursor.fetchall()
        
        if not json_columns:
            print("✅ protein表中已无JSON字段")
            return True
        
        print("🗑️  发现以下JSON字段:")
        for col_name, data_type in json_columns:
            print(f"   - {col_name} ({data_type})")
        
        # 删除JSON字段
        print("正在删除JSON字段...")
        cursor.execute("""
            ALTER TABLE protein 
            DROP COLUMN uniprot_data, 
            DROP COLUMN interpro_data
        """)
        
        conn.commit()
        print("✅ 成功删除JSON字段")
        
        # 再次验证
        cursor.execute("""
            SELECT COLUMN_NAME, DATA_TYPE 
            FROM INFORMATION_SCHEMA.COLUMNS 
            WHERE TABLE_SCHEMA = DATABASE() 
            AND TABLE_NAME = 'protein' 
            AND DATA_TYPE = 'json'
        """)
        remaining_json = cursor.fetchall()
        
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

def verify_optimization():
    """验证优化结果"""
    conn = get_connection()
    if not conn:
        return False
    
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
            ('interpro_entry', 'InterPro条目'),
            ('protein_interpro_mapping', 'InterPro映射'),
            ('similar_protein_simple', '相似蛋白质'),
            ('protein_sequence', '蛋白质序列')
        ]
        
        print("\n📊 数据库优化后统计:")
        total_records = 0
        for table, desc in tables:
            cursor.execute(f"SELECT COUNT(*) FROM {table}")
            count = cursor.fetchone()[0]
            total_records += count
            print(f"   {desc:20} {count:>10,} 条记录")
        
        print(f"   {'总计':20} {total_records:>10,} 条记录")
        
        # 检查protein表结构
        cursor.execute("DESCRIBE protein")
        columns = cursor.fetchall()
        
        print(f"\n🔍 protein表结构 (共{len(columns)}个字段):")
        has_json = False
        for col in columns:
            col_name, col_type = col[0], col[1]
            if 'json' in col_type.lower():
                has_json = True
                print(f"   ⚠️  {col_name:25} {col_type}")
            else:
                print(f"   ✅ {col_name:25} {col_type}")
        
        if has_json:
            print("\n⚠️  警告: protein表中仍有JSON字段")
        else:
            print("\n✅ 优化完成: protein表已完全结构化")
        
        cursor.close()
        return not has_json
        
    except Exception as e:
        print(f"❌ 验证失败: {e}")
        return False
    finally:
        conn.close()

def main():
    print("=" * 80)
    print("数据库优化清理工具")
    print("=" * 80)
    
    # 删除JSON字段
    if not drop_json_columns():
        return
    
    print("\n" + "=" * 80)
    
    # 验证优化结果
    verify_optimization()

if __name__ == "__main__":
    main()
