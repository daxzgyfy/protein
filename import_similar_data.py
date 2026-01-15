#!/usr/bin/env python3
"""
导入similar数据到数据库protein_new的similar_protein_simple表
"""
import os
import json
import pymysql
from datetime import datetime
import argparse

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

def check_existing_records(conn, source_uniprot, similar_uniprot):
    """检查记录是否已存在"""
    try:
        cursor = conn.cursor()
        sql = """
        SELECT COUNT(*) FROM similar_protein_simple 
        WHERE source_uniprot = %s AND similar_uniprot = %s
        """
        cursor.execute(sql, (source_uniprot, similar_uniprot))
        count = cursor.fetchone()[0]
        cursor.close()
        return count > 0
    except Exception as e:
        print(f"❌ 检查记录失败: {e}")
        return False

def import_jsonl_file(filepath, source_uniprot, limit=None, skip_existing=True):
    """导入单个JSONL文件"""
    if not os.path.exists(filepath):
        print(f"❌ 文件不存在: {filepath}")
        return 0
    
    conn = get_connection()
    if not conn:
        return 0
    
    try:
        cursor = conn.cursor()
        imported = 0
        skipped = 0
        duplicate = 0
        error = 0
        
        print(f"📄 处理文件: {os.path.basename(filepath)}")
        print(f"   源蛋白质: {source_uniprot}")
        
        with open(filepath, 'r', encoding='utf-8') as f:
            lines = f.readlines()
        
        print(f"   总记录数: {len(lines):,}")
        
        if limit and limit > 0:
            lines = lines[:limit]
            print(f"   限制导入: {limit} 条")
        
        for i, line in enumerate(lines):
            if (i + 1) % 1000 == 0:
                print(f"   处理进度: {i+1}/{len(lines)} (导入: {imported}, 跳过: {skipped}, 重复: {duplicate}, 错误: {error})")
            
            try:
                record = json.loads(line.strip())
                similar_uniprot = record.get('accession')
                source_from_record = record.get('source_protein')
                
                # 使用文件中的source_protein或参数指定的source_uniprot
                actual_source = source_from_record if source_from_record else source_uniprot
                
                if not similar_uniprot:
                    error += 1
                    continue
                
                # 检查是否已存在
                if skip_existing and check_existing_records(conn, actual_source, similar_uniprot):
                    duplicate += 1
                    continue
                
                # 插入新记录
                sql = """
                INSERT INTO similar_protein_simple (source_uniprot, similar_uniprot, created_at)
                VALUES (%s, %s, NOW())
                ON DUPLICATE KEY UPDATE source_uniprot = source_uniprot
                """
                cursor.execute(sql, (actual_source, similar_uniprot))
                imported += 1
                
            except pymysql.err.IntegrityError:
                # 唯一约束冲突，视为重复
                duplicate += 1
                continue
            except Exception as e:
                error += 1
                continue
        
        conn.commit()
        cursor.close()
        
        print(f"✅ 完成处理:")
        print(f"   成功导入: {imported:,} 条")
        print(f"   跳过: {skipped:,} 条")
        print(f"   重复: {duplicate:,} 条")
        print(f"   错误: {error:,} 条")
        
        return imported
    
    except Exception as e:
        print(f"❌ 导入过程出错: {e}")
        conn.rollback()
        return 0
    finally:
        conn.close()

def import_all_similar_files(directory="data/similar", limit_per_file=None, skip_existing=True):
    """导入目录下所有similar文件"""
    if not os.path.exists(directory):
        print(f"❌ 目录不存在: {directory}")
        return 0
    
    total_imported = 0
    
    # 按文件名排序，优先处理新文件
    files = []
    for filename in os.listdir(directory):
        if filename.endswith('.jsonl'):
            filepath = os.path.join(directory, filename)
            
            # 解析文件名获取source_uniprot
            parts = filename.split('_')
            if len(parts) >= 2:
                source_uniprot = parts[0]
            else:
                source_uniprot = None
            
            files.append({
                'filename': filename,
                'filepath': filepath,
                'source_uniprot': source_uniprot,
                'mtime': os.path.getmtime(filepath)
            })
    
    # 按修改时间排序（最新的优先）
    files.sort(key=lambda x: x['mtime'], reverse=True)
    
    print(f"📁 发现 {len(files)} 个JSONL文件:")
    for file_info in files:
        print(f"  - {file_info['filename']} (源蛋白质: {file_info['source_uniprot']})")
    
    for file_info in files:
        print(f"\n{'='*80}")
        imported = import_jsonl_file(
            file_info['filepath'], 
            file_info['source_uniprot'], 
            limit=limit_per_file,
            skip_existing=skip_existing
        )
        total_imported += imported
    
    return total_imported

def get_database_stats():
    """获取数据库统计信息"""
    conn = get_connection()
    if not conn:
        return
    
    try:
        cursor = conn.cursor()
        
        # 获取总记录数
        cursor.execute("SELECT COUNT(*) FROM similar_protein_simple")
        total = cursor.fetchone()[0]
        
        # 按source_uniprot分组统计
        cursor.execute("""
            SELECT source_uniprot, COUNT(*) as cnt 
            FROM similar_protein_simple 
            GROUP BY source_uniprot 
            ORDER BY cnt DESC
        """)
        stats = cursor.fetchall()
        
        print(f"\n📊 数据库当前统计:")
        print(f"   总记录数: {total:,}")
        print(f"   按源蛋白质统计:")
        for source, cnt in stats:
            print(f"     - {source}: {cnt:,} 条")
        
        cursor.close()
    except Exception as e:
        print(f"❌ 获取统计信息失败: {e}")
    finally:
        conn.close()

def main():
    parser = argparse.ArgumentParser(
        description='导入similar数据到数据库',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""示例:
  python import_similar_data.py                          # 导入所有文件
  python import_similar_data.py --limit 1000             # 每个文件最多导入1000条
  python import_similar_data.py --no-skip-existing       # 不跳过已存在的记录（会报错）
  python import_similar_data.py --file data/similar/A0A017SEF3_similar_20260115_144315.jsonl
  python import_similar_data.py --stats                  # 仅显示统计信息
        """
    )
    
    parser.add_argument('--file', help='指定单个文件路径')
    parser.add_argument('--source', help='指定源蛋白质ID（用于单个文件导入）')
    parser.add_argument('--limit', type=int, help='每个文件最多导入的记录数')
    parser.add_argument('--no-skip-existing', action='store_true', help='不跳过已存在的记录')
    parser.add_argument('--stats', action='store_true', help='仅显示统计信息')
    
    args = parser.parse_args()
    
    print("=" * 80)
    print("导入similar数据到数据库protein_new")
    print("=" * 80)
    
    # 测试数据库连接
    conn = get_connection()
    if not conn:
        return 1
    conn.close()
    
    if args.stats:
        get_database_stats()
        return 0
    
    skip_existing = not args.no_skip_existing
    
    if args.file:
        # 导入单个文件
        if not os.path.exists(args.file):
            print(f"❌ 文件不存在: {args.file}")
            return 1
        
        # 如果未指定source，从文件名解析
        source_uniprot = args.source
        if not source_uniprot:
            filename = os.path.basename(args.file)
            parts = filename.split('_')
            if len(parts) >= 2:
                source_uniprot = parts[0]
            else:
                source_uniprot = input("请输入源蛋白质ID: ")
        
        imported = import_jsonl_file(args.file, source_uniprot, args.limit, skip_existing)
        print(f"\n✅ 总共导入: {imported:,} 条记录")
    else:
        # 导入所有文件
        print("🚀 开始导入所有similar数据文件...")
        total_imported = import_all_similar_files(
            directory="data/similar",
            limit_per_file=args.limit,
            skip_existing=skip_existing
        )
        print(f"\n✅ 批量导入完成")
        print(f"   总共导入: {total_imported:,} 条记录")
    
    # 显示最终统计
    get_database_stats()
    
    print(f"\n" + "=" * 80)
    
    return 0

if __name__ == "__main__":
    import sys
    sys.exit(main())
