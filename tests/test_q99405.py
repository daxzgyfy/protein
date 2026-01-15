#!/usr/bin/env python3
"""
测试Q99405完整数据获取

功能：
1. 验证现有数据完整性
2. 测试数据获取功能
3. 检查三种数据是否齐全
"""
import os
import json
import sys
from datetime import datetime

def check_uniprot_data(accession="Q99405"):
    """检查UniProt数据"""
    print(f"\n1. 检查UniProt数据: {accession}")
    filepath = f"data/uniprot/{accession}.json"
    
    if not os.path.exists(filepath):
        print(f"  ❌ 文件不存在: {filepath}")
        return False
    
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        file_size = os.path.getsize(filepath)
        protein_name = data.get('uniProtkbId', '未知')
        organism = data.get('organism', {}).get('scientificName', '未知')
        seq_length = data.get('sequence', {}).get('length', '未知')
        entry_type = data.get('entryType', '未知')
        
        print(f"  ✅ 文件存在: {filepath} ({file_size:,} 字节)")
        print(f"     蛋白质名称: {protein_name}")
        print(f"     生物体: {organism}")
        print(f"     序列长度: {seq_length}")
        print(f"     条目类型: {entry_type}")
        
        # 检查关键字段
        required_fields = ['uniProtkbId', 'organism', 'sequence']
        missing_fields = [field for field in required_fields if field not in data]
        if missing_fields:
            print(f"  ⚠️  缺少字段: {missing_fields}")
            return False
            
        return True
        
    except Exception as e:
        print(f"  ❌ 读取失败: {e}")
        return False

def check_interpro_data(accession="Q99405"):
    """检查InterPro数据"""
    print(f"\n2. 检查InterPro数据: {accession}")
    filepath = f"data/interpro/{accession}.json"
    
    if not os.path.exists(filepath):
        print(f"  ❌ 文件不存在: {filepath}")
        return False, None
    
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        file_size = os.path.getsize(filepath)
        print(f"  ✅ 文件存在: {filepath} ({file_size:,} 字节)")
        
        # 提取关键信息
        metadata = data.get('metadata', {})
        ida = metadata.get('ida_accession')
        protein_name = metadata.get('name', '未知')
        description = metadata.get('description', ['未知'])[0][:100] + '...' if metadata.get('description') else '未知'
        length = metadata.get('length', '未知')
        
        if ida:
            print(f"  ✅ IDA: {ida[:20]}...")
        else:
            print(f"  ⚠️  未找到IDA")
        
        print(f"     蛋白质名称: {protein_name}")
        print(f"     描述: {description}")
        print(f"     长度: {length}")
        
        # 检查相似蛋白质数量
        counters = metadata.get('counters', {})
        similar_count = counters.get('similar_proteins', 0)
        if similar_count:
            print(f"     相似蛋白质总数: {similar_count:,}")
        
        # 检查结果数量
        results = data.get('results', [])
        print(f"     InterPro结果数量: {len(results)}")
        
        return True, ida
        
    except Exception as e:
        print(f"  ❌ 读取失败: {e}")
        return False, None

def check_similar_data(accession="Q99405"):
    """检查相似蛋白质数据"""
    print(f"\n3. 检查相似蛋白质数据: {accession}")
    
    similar_dir = "data/similar"
    if not os.path.exists(similar_dir):
        print(f"  ❌ 目录不存在: {similar_dir}")
        return False, 0
    
    # 查找相关文件
    similar_files = []
    for filename in os.listdir(similar_dir):
        if filename.startswith(accession) and filename.endswith('.jsonl'):
            filepath = os.path.join(similar_dir, filename)
            similar_files.append((filepath, os.path.getmtime(filepath)))
    
    if not similar_files:
        print(f"  ❌ 未找到相似蛋白质文件")
        return False, 0
    
    # 按修改时间排序，取最新的
    similar_files.sort(key=lambda x: x[1], reverse=True)
    latest_file = similar_files[0][0]
    
    try:
        file_size = os.path.getsize(latest_file)
        print(f"  ✅ 最新文件: {os.path.basename(latest_file)} ({file_size:,} 字节)")
        
        # 统计行数
        with open(latest_file, 'r', encoding='utf-8') as f:
            lines = f.readlines()
        
        total_lines = len(lines)
        print(f"     记录数: {total_lines:,} 条")
        
        # 解析并显示统计信息
        accessions = set()
        source_proteins = set()
        pages = set()
        
        for line in lines[:100]:  # 只检查前100行
            try:
                record = json.loads(line.strip())
                if 'accession' in record:
                    accessions.add(record['accession'])
                if 'source_protein' in record:
                    source_proteins.add(record['source_protein'])
                if 'page' in record:
                    pages.add(record['page'])
            except:
                pass
        
        print(f"     唯一accession数量: {len(accessions)}")
        print(f"     来源蛋白质: {', '.join(source_proteins)}")
        if pages:
            print(f"     页数范围: {min(pages)}-{max(pages)}")
        
        # 显示前5条记录
        if lines:
            print(f"     前5条记录:")
            for i, line in enumerate(lines[:5]):
                print(f"       {i+1}: {line.strip()}")
        
        return True, total_lines
        
    except Exception as e:
        print(f"  ❌ 读取失败: {e}")
        return False, 0

def check_data_consistency():
    """检查数据一致性"""
    print(f"\n4. 数据一致性检查")
    
    # 从InterPro数据获取相似蛋白质总数
    interpro_file = "data/interpro/Q99405.json"
    if os.path.exists(interpro_file):
        try:
            with open(interpro_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            expected_count = data.get('metadata', {}).get('counters', {}).get('similar_proteins', 0)
            
            # 获取实际相似蛋白质数量
            similar_dir = "data/similar"
            actual_count = 0
            for filename in os.listdir(similar_dir):
                if filename.startswith('Q99405') and filename.endswith('.jsonl'):
                    filepath = os.path.join(similar_dir, filename)
                    with open(filepath, 'r', encoding='utf-8') as f:
                        actual_count += len(f.readlines())
            
            print(f"  InterPro报告相似蛋白质总数: {expected_count:,}")
            print(f"  实际获取的相似蛋白质记录: {actual_count:,}")
            
            if expected_count > 0:
                completion_rate = actual_count / expected_count * 100
                print(f"  完成率: {completion_rate:.1f}%")
                
                if actual_count >= expected_count:
                    print(f"  ✅ 数据完整")
                elif actual_count > 0:
                    print(f"  ⚠️  数据不完整，可继续获取")
                else:
                    print(f"  ❌ 无数据")
            else:
                print(f"  ⚠️  预期数量为0")
                
        except Exception as e:
            print(f"  ❌ 一致性检查失败: {e}")
    else:
        print(f"  ⚠️  InterPro文件不存在，跳过一致性检查")

def main():
    print("=" * 80)
    print("Q99405 数据完整性测试")
    print("=" * 80)
    
    accession = "Q99405"
    
    # 检查三种数据
    uniprot_ok = check_uniprot_data(accession)
    interpro_ok, ida = check_interpro_data(accession)
    similar_ok, similar_count = check_similar_data(accession)
    
    # 数据一致性检查
    check_data_consistency()
    
    print(f"\n" + "=" * 80)
    print("测试结果汇总")
    print("=" * 80)
    
    results = {
        "UniProt数据": "✅ 通过" if uniprot_ok else "❌ 失败",
        "InterPro数据": "✅ 通过" if interpro_ok else "❌ 失败",
        "IDA提取": "✅ 成功" if ida else "❌ 失败",
        "相似蛋白质数据": f"✅ 通过 ({similar_count:,} 条)" if similar_ok else "❌ 失败",
        "总体状态": "✅ 完整" if all([uniprot_ok, interpro_ok, similar_ok]) else "⚠️  不完整"
    }
    
    for key, value in results.items():
        print(f"{key:20} {value}")
    
    print(f"\n建议:")
    if all([uniprot_ok, interpro_ok, similar_ok]):
        print("1. ✅ 所有三种数据都已成功获取")
        print("2. 可以使用脚本继续获取更多相似蛋白质（如果需要）")
        print("3. 数据已准备好用于进一步分析")
    else:
        if not uniprot_ok:
            print("1. ❌ UniProt数据缺失，需要重新获取")
        if not interpro_ok:
            print("2. ❌ InterPro数据缺失，需要重新获取")
        if not similar_ok:
            print("3. ❌ 相似蛋白质数据缺失，需要重新获取")
        
        print("\n重新获取命令:")
        print(f"  python fetch_protein_data_improved.py {accession}")
        print(f"  python fetch_protein_data_simple.py {accession}")
    
    print(f"\n" + "=" * 80)
    
    return 0 if all([uniprot_ok, interpro_ok, similar_ok]) else 1

if __name__ == "__main__":
    sys.exit(main())
