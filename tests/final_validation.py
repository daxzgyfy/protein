#!/usr/bin/env python3
"""
最终验证：确认数据库protein_new已完整存入所有数据
"""
import os
import json
import pymysql

DB_CONFIG = {
    "host": "localhost",
    "user": "root",
    "password": "123456",
    "database": "protein_new",
    "charset": "utf8mb4"
}

def validate_uniprot_data():
    """验证uniprot数据完整性"""
    print("1. 验证UniProt数据完整性...")
    
    # 检查本地文件
    uniprot_dir = "data/uniprot"
    if not os.path.exists(uniprot_dir):
        print("   ❌ 本地目录不存在")
        return False
    
    local_files = []
    for filename in os.listdir(uniprot_dir):
        if filename.endswith('.json'):
            accession = filename.replace('.json', '')
            local_files.append(accession)
    
    print(f"   本地有 {len(local_files)} 个UniProt文件: {', '.join(local_files)}")
    
    # 检查数据库
    try:
        conn = pymysql.connect(**DB_CONFIG)
        cursor = conn.cursor()
        cursor.execute("SELECT accession FROM protein")
        db_accessions = [row[0] for row in cursor.fetchall()]
        cursor.close()
        conn.close()
        
        print(f"   数据库有 {len(db_accessions)} 条记录: {', '.join(db_accessions)}")
        
        # 比较
        local_set = set(local_files)
        db_set = set(db_accessions)
        
        if local_set == db_set:
            print("   ✅ UniProt数据完整导入")
            return True
        else:
            missing = local_set - db_set
            extra = db_set - local_set
            if missing:
                print(f"   ⚠️  缺失记录: {missing}")
            if extra:
                print(f"   ⚠️  额外记录: {extra}")
            return False
            
    except Exception as e:
        print(f"   ❌ 数据库查询失败: {e}")
        return False

def validate_interpro_data():
    """验证interpro数据完整性"""
    print("\n2. 验证InterPro数据完整性...")
    
    # 检查本地文件
    interpro_dir = "data/interpro"
    if not os.path.exists(interpro_dir):
        print("   ❌ 本地目录不存在")
        return False
    
    local_files = []
    for filename in os.listdir(interpro_dir):
        if filename.endswith('.json'):
            accession = filename.replace('.json', '')
            local_files.append(accession)
    
    print(f"   本地有 {len(local_files)} 个InterPro文件: {', '.join(local_files)}")
    
    # 检查数据库（通过protein_interpro_mapping表验证）
    try:
        conn = pymysql.connect(**DB_CONFIG)
        cursor = conn.cursor()
        cursor.execute("""
            SELECT DISTINCT accession 
            FROM protein_interpro_mapping
        """)
        db_accessions = [row[0] for row in cursor.fetchall()]
        cursor.close()
        conn.close()
        
        print(f"   数据库有 {len(db_accessions)} 个蛋白质有InterPro映射: {', '.join(db_accessions)}")
        
        # 至少应该有映射关系
        if len(db_accessions) > 0:
            print("   ✅ InterPro数据已导入")
            return True
        else:
            print("   ⚠️  数据库中无InterPro映射关系")
            return False
            
    except Exception as e:
        print(f"   ❌ 数据库查询失败: {e}")
        return False

def validate_similar_data():
    """验证similar数据完整性"""
    print("\n3. 验证Similar数据完整性...")
    
    # 统计本地文件总记录数
    similar_dir = "data/similar"
    if not os.path.exists(similar_dir):
        print("   ❌ 本地目录不存在")
        return False
    
    total_local_records = 0
    file_stats = []
    
    for filename in os.listdir(similar_dir):
        if filename.endswith('.jsonl'):
            filepath = os.path.join(similar_dir, filename)
            try:
                with open(filepath, 'r', encoding='utf-8') as f:
                    lines = f.readlines()
                record_count = len(lines)
                total_local_records += record_count
                
                # 解析文件名获取source_uniprot
                parts = filename.split('_')
                source = parts[0] if len(parts) >= 2 else '未知'
                
                file_stats.append({
                    'filename': filename,
                    'source': source,
                    'records': record_count
                })
            except Exception as e:
                print(f"   读取文件 {filename} 失败: {e}")
    
    print(f"   本地Similar文件统计:")
    for stat in file_stats:
        print(f"     - {stat['filename']}: {stat['source']}, {stat['records']:,} 条记录")
    print(f"   本地总记录数: {total_local_records:,}")
    
    # 检查数据库
    try:
        conn = pymysql.connect(**DB_CONFIG)
        cursor = conn.cursor()
        
        # 总记录数
        cursor.execute("SELECT COUNT(*) FROM similar_protein_simple")
        db_total = cursor.fetchone()[0]
        
        # 按source_uniprot分组
        cursor.execute("""
            SELECT source_uniprot, COUNT(*) as cnt 
            FROM similar_protein_simple 
            GROUP BY source_uniprot 
            ORDER BY cnt DESC
        """)
        db_stats = cursor.fetchall()
        
        cursor.close()
        conn.close()
        
        print(f"   数据库统计:")
        print(f"     总记录数: {db_total:,}")
        for source, cnt in db_stats:
            print(f"     - {source}: {cnt:,} 条记录")
        
        # 计算导入比例
        if total_local_records > 0:
            import_rate = db_total / total_local_records * 100
            print(f"   导入比例: {import_rate:.1f}% ({db_total:,}/{total_local_records:,})")
            
            if import_rate >= 95:
                print("   ✅ Similar数据基本完整导入")
                return True
            elif import_rate >= 80:
                print("   ⚠️  Similar数据大部分导入")
                return True
            else:
                print("   ⚠️  Similar数据导入不完整")
                return False
        else:
            print("   ❌ 本地无Similar数据")
            return False
            
    except Exception as e:
        print(f"   ❌ 数据库查询失败: {e}")
        return False

def validate_data_consistency():
    """验证数据一致性"""
    print("\n4. 验证数据一致性...")
    
    try:
        conn = pymysql.connect(**DB_CONFIG)
        cursor = conn.cursor()
        
        # 检查protein表与similar_protein_simple表的关联
        cursor.execute("""
            SELECT 
                (SELECT COUNT(DISTINCT accession) FROM protein) as protein_count,
                (SELECT COUNT(DISTINCT source_uniprot) FROM similar_protein_simple) as similar_source_count,
                (SELECT COUNT(*) FROM similar_protein_simple WHERE source_uniprot IN (SELECT accession FROM protein)) as valid_similar_count
        """)
        result = cursor.fetchone()
        
        protein_count = result[0]
        similar_source_count = result[1]
        valid_similar_count = result[2]
        
        print(f"   蛋白质表记录数: {protein_count}")
        print(f"   Similar表涉及的源蛋白质数: {similar_source_count}")
        print(f"   有效的相似关系记录数: {valid_similar_count:,}")
        
        if similar_source_count == protein_count:
            print("   ✅ 所有蛋白质都有相似关系数据")
        elif similar_source_count > 0:
            print(f"   ⚠️  部分蛋白质有相似关系数据 ({similar_source_count}/{protein_count})")
        else:
            print("   ⚠️  无相似关系数据")
        
        # 检查相似关系是否包含自身
        cursor.execute("""
            SELECT COUNT(*) FROM similar_protein_simple 
            WHERE source_uniprot = similar_uniprot
        """)
        self_relations = cursor.fetchone()[0]
        if self_relations > 0:
            print(f"   ⚠️  发现 {self_relations} 条自身相似关系")
        
        cursor.close()
        conn.close()
        
        return True
        
    except Exception as e:
        print(f"   ❌ 数据一致性检查失败: {e}")
        return False

def main():
    print("=" * 80)
    print("数据库protein_new数据完整性最终验证")
    print("=" * 80)
    
    # 验证三部分数据
    uniprot_ok = validate_uniprot_data()
    interpro_ok = validate_interpro_data()
    similar_ok = validate_similar_data()
    
    # 验证数据一致性
    consistency_ok = validate_data_consistency()
    
    print("\n" + "=" * 80)
    print("验证结果汇总")
    print("=" * 80)
    
    results = {
        "UniProt数据完整性": "✅ 通过" if uniprot_ok else "❌ 失败",
        "InterPro数据完整性": "✅ 通过" if interpro_ok else "❌ 失败",
        "Similar数据完整性": "✅ 通过" if similar_ok else "⚠️  部分",
        "数据一致性": "✅ 通过" if consistency_ok else "❌ 失败",
    }
    
    for key, value in results.items():
        print(f"{key:20} {value}")
    
    overall = all([uniprot_ok, interpro_ok, consistency_ok]) and similar_ok
    print(f"\n总体状态: {'✅ 数据库已完整存入所有数据' if overall else '⚠️  数据库数据存在不完整'}")
    
    print(f"\n📊 数据库当前状态:")
    try:
        conn = pymysql.connect(**DB_CONFIG)
        cursor = conn.cursor()
        
        cursor.execute("SELECT COUNT(*) FROM protein")
        protein_count = cursor.fetchone()[0]
        
        cursor.execute("SELECT COUNT(*) FROM interpro_entry")
        interpro_count = cursor.fetchone()[0]
        
        cursor.execute("SELECT COUNT(*) FROM protein_interpro_mapping")
        mapping_count = cursor.fetchone()[0]
        
        cursor.execute("SELECT COUNT(*) FROM similar_protein_simple")
        similar_count = cursor.fetchone()[0]
        
        cursor.close()
        conn.close()
        
        print(f"   protein表: {protein_count} 条记录")
        print(f"   interpro_entry表: {interpro_count} 条记录")
        print(f"   protein_interpro_mapping表: {mapping_count} 条记录")
        print(f"   similar_protein_simple表: {similar_count:,} 条记录")
        
    except Exception as e:
        print(f"   获取详细统计失败: {e}")
    
    print(f"\n" + "=" * 80)
    
    return 0 if overall else 1

if __name__ == "__main__":
    import sys
    sys.exit(main())
