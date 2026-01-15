#!/usr/bin/env python3
"""
验证数据导入结果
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

def validate_data():
    """验证导入的数据"""
    conn = get_connection()
    if not conn:
        return
    
    print("=" * 80)
    print("验证数据导入结果")
    print("=" * 80)
    
    try:
        cursor = conn.cursor()
        
        # 1. 检查protein表
        cursor.execute("SELECT COUNT(*) as cnt, GROUP_CONCAT(accession) as accessions FROM protein")
        protein_result = cursor.fetchone()
        print(f"✅ protein表: {protein_result[0]} 条记录")
        if protein_result[1]:
            print(f"   蛋白质: {protein_result[1]}")
        
        # 2. 检查相似蛋白质数据
        cursor.execute("SELECT COUNT(*) FROM similar_protein_simple")
        similar_count = cursor.fetchone()[0]
        print(f"✅ 相似蛋白质: {similar_count:,} 条记录")
        
        # 按源蛋白质统计
        cursor.execute("""
            SELECT source_uniprot, COUNT(*) as cnt 
            FROM similar_protein_simple 
            GROUP BY source_uniprot 
            ORDER BY cnt DESC
        """)
        similar_stats = cursor.fetchall()
        print(f"   按源蛋白质统计:")
        for source, cnt in similar_stats:
            print(f"     - {source}: {cnt:,} 条")
        
        # 3. 检查InterPro数据
        cursor.execute("SELECT COUNT(*) FROM interpro_entry")
        interpro_entry_count = cursor.fetchone()[0]
        print(f"🔍 InterPro条目: {interpro_entry_count} 条记录")
        
        cursor.execute("SELECT COUNT(*) FROM protein_interpro_mapping")
        mapping_count = cursor.fetchone()[0]
        print(f"🔍 InterPro映射: {mapping_count} 条记录")
        
        if interpro_entry_count == 0 or mapping_count == 0:
            print("⚠️  警告: InterPro数据可能未正确导入")
            print("   检查可能的原因:")
            print("   1. InterPro JSON文件结构可能不符合预期")
            print("   2. 导入脚本可能需要调整")
            print("   3. InterPro数据可能不存在")
        
        # 4. 检查其他表
        tables = [
            ('protein_sequence', '蛋白质序列'),
            ('protein_comment', '注释'),
            ('protein_feature', '特征'),
            ('protein_reference', '参考文献'),
            ('protein_keyword', '关键词'),
            ('protein_cross_reference', '交叉引用'),
            ('protein_go_term', 'GO术语'),
            ('protein_secondary_accession', '二级accession'),
            ('protein_lineage', '分类谱系'),
        ]
        
        print(f"\n📊 其他表记录数:")
        for table, desc in tables:
            try:
                cursor.execute(f"SELECT COUNT(*) FROM {table}")
                count = cursor.fetchone()[0]
                print(f"   {desc:20} {count:>10} 条记录")
            except Exception as e:
                print(f"   {desc:20} 查询失败: {e}")
        
        # 5. 检查数据完整性
        print(f"\n🔍 数据完整性检查:")
        
        # 检查是否有蛋白质缺少序列
        cursor.execute("""
            SELECT p.accession, p.protein_name 
            FROM protein p 
            LEFT JOIN protein_sequence ps ON p.accession = ps.accession 
            WHERE ps.accession IS NULL
        """)
        missing_sequence = cursor.fetchall()
        if missing_sequence:
            print(f"⚠️  缺少序列数据的蛋白质:")
            for acc, name in missing_sequence:
                print(f"     - {acc}: {name}")
        else:
            print(f"✅ 所有蛋白质都有序列数据")
        
        # 检查相似蛋白质数量是否与protein表中的similar_proteins_count匹配
        cursor.execute("""
            SELECT p.accession, p.similar_proteins_count as expected,
                   COUNT(s.similar_uniprot) as actual
            FROM protein p
            LEFT JOIN similar_protein_simple s ON p.accession = s.source_uniprot
            GROUP BY p.accession, p.similar_proteins_count
        """)
        similar_comparison = cursor.fetchall()
        print(f"\n🔍 相似蛋白质数量比较:")
        for acc, expected, actual in similar_comparison:
            if expected == actual:
                print(f"   ✅ {acc}: 预期 {expected:,}, 实际 {actual:,}")
            else:
                print(f"   ⚠️  {acc}: 预期 {expected:,}, 实际 {actual:,} (差异: {actual - expected:,})")
        
        cursor.close()
        
    except Exception as e:
        print(f"❌ 验证过程出错: {e}")
        import traceback
        traceback.print_exc()
    finally:
        conn.close()

def check_interpro_json_structure():
    """检查InterPro JSON文件结构"""
    import os
    import json
    
    print(f"\n🔍 检查InterPro JSON文件结构")
    
    interpro_dir = "data/interpro"
    if not os.path.exists(interpro_dir):
        print(f"❌ 目录不存在: {interpro_dir}")
        return
    
    files = [f for f in os.listdir(interpro_dir) if f.endswith('.json')]
    if not files:
        print(f"⚠️  无JSON文件")
        return
    
    for filename in files[:2]:  # 检查前2个文件
        filepath = os.path.join(interpro_dir, filename)
        print(f"\n📄 检查文件: {filename}")
        
        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            # 检查关键字段
            print(f"   关键字段:")
            print(f"     - metadata: {'存在' if 'metadata' in data else '不存在'}")
            if 'metadata' in data:
                metadata = data['metadata']
                print(f"     - accession: {metadata.get('accession', '无')}")
                print(f"     - counters: {'存在' if 'counters' in metadata else '不存在'}")
                if 'counters' in metadata:
                    counters = metadata['counters']
                    print(f"     - entries计数: {counters.get('entries', '无')}")
                    print(f"     - similar_proteins计数: {counters.get('similar_proteins', '无')}")
            
            # 检查是否有entries字段
            print(f"     - entries字段: {'存在' if 'entries' in data else '不存在'}")
            if 'entries' in data:
                entries = data['entries']
                print(f"       条目数: {len(entries)}")
                if entries:
                    first_entry = entries[0]
                    print(f"       第一个条目: {first_entry.get('accession', '无ID')}")
            
        except Exception as e:
            print(f"   ❌ 读取失败: {e}")

def main():
    validate_data()
    check_interpro_json_structure()

if __name__ == "__main__":
    main()
