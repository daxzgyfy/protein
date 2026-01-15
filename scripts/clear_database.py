#!/usr/bin/env python3
"""
清空数据库所有表，准备重新从JSON文件导入
"""
import argparse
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

def clear_database():
    """清空数据库所有表"""
    conn = get_connection()
    if not conn:
        return False
    
    try:
        cursor = conn.cursor()
        
        # 禁用外键检查
        cursor.execute("SET FOREIGN_KEY_CHECKS = 0")
        
        # 按依赖顺序清空表（从子表到父表）
        tables = [
            'protein_go_term',
            'protein_interpro_mapping',
            'protein_lineage',
            'protein_secondary_accession',
            'protein_cross_reference',
            'protein_keyword',
            'protein_reference',
            'protein_feature',
            'protein_comment',
            'similar_protein_simple',
            'protein_sequence',
            'protein',
            'interpro_entry'
        ]
        
        for table in tables:
            try:
                cursor.execute(f"TRUNCATE TABLE {table}")
                print(f"✅ 清空表: {table}")
            except Exception as e:
                print(f"⚠️  清空表 {table} 失败: {e}")
                # 如果TRUNCATE失败，尝试DELETE
                try:
                    cursor.execute(f"DELETE FROM {table}")
                    print(f"✅ 删除表 {table} 所有记录")
                except Exception as e2:
                    print(f"❌ 删除表 {table} 记录失败: {e2}")
        
        # 启用外键检查
        cursor.execute("SET FOREIGN_KEY_CHECKS = 1")
        
        conn.commit()
        print("✅ 数据库清空完成")
        
        # 验证清空结果
        cursor.execute("SELECT table_name, table_rows FROM information_schema.tables WHERE table_schema = DATABASE()")
        tables_info = cursor.fetchall()
        
        print(f"\n📊 清空后表记录数:")
        for table_name, table_rows in tables_info:
            row_count = table_rows if table_rows is not None else 0
            print(f"   {table_name:30} {row_count:>10} 条记录")
        
        cursor.close()
        return True
        
    except Exception as e:
        print(f"❌ 清空数据库失败: {e}")
        conn.rollback()
        return False
    finally:
        conn.close()

def main():
    parser = argparse.ArgumentParser(description='清空数据库protein_new')
    parser.add_argument('--force', action='store_true', help='非交互模式，强制清空')
    args = parser.parse_args()
    
    print("=" * 80)
    print("清空数据库 protein_new")
    print("=" * 80)
    
    if not args.force:
        print("⚠️  警告：这将删除所有数据！")
        confirm = input("是否继续？(输入 'yes' 确认): ")
        if confirm.lower() != 'yes':
            print("取消操作")
            return
    
    if clear_database():
        print("\n✅ 数据库已清空，可以重新导入数据")
    else:
        print("\n❌ 数据库清空失败")

if __name__ == "__main__":
    main()
