#!/usr/bin/env python3
"""
检查数据库protein_new是否能完整存入data中的uniprot、interpro和similar的相关数据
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

def test_database_connection():
    """测试数据库连接"""
    print("1. 测试数据库连接...")
    try:
        conn = pymysql.connect(**DB_CONFIG)
        cursor = conn.cursor()
        cursor.execute("SELECT DATABASE()")
        db_name = cursor.fetchone()[0]
        print(f"   ✅ 连接成功，当前数据库: {db_name}")
        
        # 检查数据库版本
        cursor.execute("SELECT VERSION()")
        version = cursor.fetchone()[0]
        print(f"   MySQL版本: {version}")
        
        cursor.close()
        conn.close()
        return True
    except Exception as e:
        print(f"   ❌ 连接失败: {e}")
        return False

def check_table_structure():
    """检查表结构"""
    print("\n2. 检查表结构...")
    try:
        conn = pymysql.connect(**DB_CONFIG)
        cursor = conn.cursor()
        
        # 获取所有表
        cursor.execute("SHOW TABLES")
        tables = cursor.fetchall()
        
        if not tables:
            print("   ⚠️  数据库中没有表")
            return False
        
        print(f"   数据库中有 {len(tables)} 张表:")
        for table in tables:
            table_name = table[0]
            print(f"   - {table_name}")
            
            # 获取表结构
            cursor.execute(f"DESCRIBE {table_name}")
            columns = cursor.fetchall()
            print(f"     列数: {len(columns)}")
            
            # 获取数据量
            cursor.execute(f"SELECT COUNT(*) FROM {table_name}")
            count = cursor.fetchone()[0]
            print(f"     记录数: {count:,}")
        
        cursor.close()
        conn.close()
        return True
    except Exception as e:
        print(f"   ❌ 检查表结构失败: {e}")
        return False

def check_uniprot_files():
    """检查uniprot数据文件"""
    print("\n3. 检查uniprot数据文件...")
    uniprot_dir = "data/uniprot"
    if not os.path.exists(uniprot_dir):
        print(f"   ❌ 目录不存在: {uniprot_dir}")
        return []
    
    files = []
    for filename in os.listdir(uniprot_dir):
        if filename.endswith('.json'):
            filepath = os.path.join(uniprot_dir, filename)
            accession = filename.replace('.json', '')
            
            try:
                with open(filepath, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                
                file_size = os.path.getsize(filepath)
                protein_name = data.get('uniProtkbId', '未知')
                organism = data.get('organism', {}).get('scientificName', '未知')
                seq_length = data.get('sequence', {}).get('length', '未知')
                
                print(f"   ✅ {accession}: {protein_name} ({organism}), 长度: {seq_length}, 大小: {file_size:,} 字节")
                files.append({
                    'accession': accession,
                    'filepath': filepath,
                    'data': data,
                    'protein_name': protein_name,
                    'organism': organism,
                    'seq_length': seq_length
                })
            except Exception as e:
                print(f"   ❌ 读取文件失败 {filename}: {e}")
    
    print(f"   共找到 {len(files)} 个uniprot文件")
    return files

def check_interpro_files():
    """检查interpro数据文件"""
    print("\n4. 检查interpro数据文件...")
    interpro_dir = "data/interpro"
    if not os.path.exists(interpro_dir):
        print(f"   ❌ 目录不存在: {interpro_dir}")
        return []
    
    files = []
    for filename in os.listdir(interpro_dir):
        if filename.endswith('.json'):
            filepath = os.path.join(interpro_dir, filename)
            accession = filename.replace('.json', '')
            
            try:
                with open(filepath, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                
                file_size = os.path.getsize(filepath)
                metadata = data.get('metadata', {})
                ida = metadata.get('ida_accession')
                protein_name = metadata.get('name', '未知')
                length = metadata.get('length', '未知')
                
                # 相似蛋白质总数
                counters = metadata.get('counters', {})
                similar_count = counters.get('similar_proteins', 0)
                
                print(f"   ✅ {accession}: {protein_name}, IDA: {ida[:20] if ida else '无'}, 长度: {length}, 相似蛋白质: {similar_count:,}, 大小: {file_size:,} 字节")
                files.append({
                    'accession': accession,
                    'filepath': filepath,
                    'data': data,
                    'ida': ida,
                    'protein_name': protein_name,
                    'length': length,
                    'similar_count': similar_count
                })
            except Exception as e:
                print(f"   ❌ 读取文件失败 {filename}: {e}")
    
    print(f"   共找到 {len(files)} 个interpro文件")
    return files

def check_similar_files():
    """检查similar数据文件"""
    print("\n5. 检查similar数据文件...")
    similar_dir = "data/similar"
    if not os.path.exists(similar_dir):
        print(f"   ❌ 目录不存在: {similar_dir}")
        return []
    
    files = []
    for filename in os.listdir(similar_dir):
        if filename.endswith('.jsonl'):
            filepath = os.path.join(similar_dir, filename)
            
            # 解析文件名获取accession
            parts = filename.split('_')
            if len(parts) >= 2:
                accession = parts[0]
            else:
                accession = '未知'
            
            try:
                # 统计行数
                with open(filepath, 'r', encoding='utf-8') as f:
                    lines = f.readlines()
                
                file_size = os.path.getsize(filepath)
                record_count = len(lines)
                
                # 解析前几条记录
                accessions = set()
                for line in lines[:10]:  # 只检查前10行
                    try:
                        record = json.loads(line.strip())
                        if 'accession' in record:
                            accessions.add(record['accession'])
                    except:
                        pass
                
                print(f"   ✅ {filename}: 源蛋白质: {accession}, 记录数: {record_count:,}, 大小: {file_size:,} 字节")
                if accessions:
                    print(f"      示例accession: {', '.join(list(accessions)[:5])}")
                
                files.append({
                    'filename': filename,
                    'filepath': filepath,
                    'accession': accession,
                    'record_count': record_count,
                    'file_size': file_size
                })
            except Exception as e:
                print(f"   ❌ 读取文件失败 {filename}: {e}")
    
    print(f"   共找到 {len(files)} 个similar文件")
    return files

def check_data_in_database():
    """检查数据库中已有的数据"""
    print("\n6. 检查数据库中已有的数据...")
    try:
        conn = pymysql.connect(**DB_CONFIG)
        cursor = conn.cursor()
        
        # 检查protein表
        cursor.execute("SELECT COUNT(*) FROM protein")
        protein_count = cursor.fetchone()[0]
        print(f"   protein表: {protein_count:,} 条记录")
        
        if protein_count > 0:
            cursor.execute("SELECT accession, protein_name FROM protein LIMIT 5")
            proteins = cursor.fetchall()
            for acc, name in proteins:
                print(f"     - {acc}: {name}")
        
        # 检查interpro_entry表
        cursor.execute("SELECT COUNT(*) FROM interpro_entry")
        interpro_count = cursor.fetchone()[0]
        print(f"   interpro_entry表: {interpro_count:,} 条记录")
        
        # 检查similar_protein_simple表
        cursor.execute("SELECT COUNT(*) FROM similar_protein_simple")
        similar_count = cursor.fetchone()[0]
        print(f"   similar_protein_simple表: {similar_count:,} 条记录")
        
        if similar_count > 0:
            cursor.execute("SELECT source_uniprot, COUNT(*) as cnt FROM similar_protein_simple GROUP BY source_uniprot LIMIT 5")
            similar_stats = cursor.fetchall()
            for source, cnt in similar_stats:
                print(f"     - {source}: {cnt:,} 条相似关系")
        
        cursor.close()
        conn.close()
        
        return protein_count, interpro_count, similar_count
    except Exception as e:
        print(f"   ❌ 检查数据库数据失败: {e}")
        return 0, 0, 0

def main():
    print("=" * 80)
    print("数据库protein_new数据完整性检查")
    print("=" * 80)
    
    # 测试数据库连接
    if not test_database_connection():
        print("❌ 数据库连接失败，无法继续检查")
        return 1
    
    # 检查表结构
    check_table_structure()
    
    # 检查数据文件
    uniprot_files = check_uniprot_files()
    interpro_files = check_interpro_files()
    similar_files = check_similar_files()
    
    # 检查数据库中已有的数据
    protein_count, interpro_count, similar_count = check_data_in_database()
    
    print("\n" + "=" * 80)
    print("检查结果汇总")
    print("=" * 80)
    
    print(f"📁 本地数据文件:")
    print(f"   UniProt JSON文件: {len(uniprot_files)} 个")
    print(f"   InterPro JSON文件: {len(interpro_files)} 个")
    print(f"   Similar JSONL文件: {len(similar_files)} 个")
    
    print(f"\n🗄️  数据库现有数据:")
    print(f"   protein表记录: {protein_count:,} 条")
    print(f"   interpro_entry表记录: {interpro_count:,} 条")
    print(f"   similar_protein_simple表记录: {similar_count:,} 条")
    
    print(f"\n📊 数据完整性分析:")
    
    # 分析数据完整性
    if len(uniprot_files) > 0 and protein_count == 0:
        print("   ⚠️  有UniProt数据文件，但数据库中没有记录，需要导入")
    elif len(uniprot_files) > 0 and protein_count > 0:
        if protein_count >= len(uniprot_files):
            print("   ✅ UniProt数据已全部导入数据库")
        else:
            print(f"   ⚠️  UniProt数据部分导入 ({protein_count}/{len(uniprot_files)})")
    
    if len(interpro_files) > 0 and interpro_count == 0:
        print("   ⚠️  有InterPro数据文件，但数据库中没有记录，需要导入")
    elif len(interpro_files) > 0 and interpro_count > 0:
        print(f"   ✅ InterPro数据已导入数据库")
    
    if len(similar_files) > 0 and similar_count == 0:
        print("   ⚠️  有Similar数据文件，但数据库中没有记录，需要导入")
    elif len(similar_files) > 0 and similar_count > 0:
        # 估算similar记录总数
        total_similar_records = sum(f['record_count'] for f in similar_files)
        if similar_count >= total_similar_records:
            print(f"   ✅ Similar数据已全部导入数据库 ({similar_count:,}/{total_similar_records:,})")
        else:
            print(f"   ⚠️  Similar数据部分导入 ({similar_count:,}/{total_similar_records:,})")
    
    print(f"\n💡 建议:")
    if protein_count == 0 and len(uniprot_files) > 0:
        print("   1. 需要导入UniProt数据到protein表")
    if interpro_count == 0 and len(interpro_files) > 0:
        print("   2. 需要导入InterPro数据到interpro_entry表")
    if similar_count == 0 and len(similar_files) > 0:
        print("   3. 需要导入Similar数据到similar_protein_simple表")
    
    if protein_count > 0 and interpro_count > 0 and similar_count > 0:
        print("   ✅ 数据库已包含完整的三部分数据")
    else:
        print("   ⚠️  数据库数据不完整，需要补充导入")
    
    print(f"\n" + "=" * 80)
    
    return 0

if __name__ == "__main__":
    import sys
    sys.exit(main())
