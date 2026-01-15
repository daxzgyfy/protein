#!/usr/bin/env python3
"""
修复的蛋白质数据获取脚本

针对网络问题进行了特别优化：
1. 更长的超时时间
2. 更智能的重试机制
3. 处理500错误和超时
4. 改进的检查点系统
5. 更详细的错误日志
6. 使用旧的wwwapi端点解决500错误
"""
import sys
import os
import json
import time
import argparse
import ssl
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional, Tuple
import requests
import warnings
from requests.adapters import HTTPAdapter

# 忽略SSL警告
warnings.filterwarnings('ignore', message='Unverified HTTPS request')

# ==================== SSL适配器（核心修复） ====================
class SSLAdapter(HTTPAdapter):
    """自定义SSL适配器，解决SSL EOF错误"""
    def init_poolmanager(self, *args, **kwargs):
        # 创建SSL上下文，降低安全级别以兼容EBI服务器
        context = ssl.create_default_context()
        context.set_ciphers('DEFAULT@SECLEVEL=1')
        context.check_hostname = False
        context.verify_mode = ssl.CERT_NONE
        kwargs['ssl_context'] = context
        return super().init_poolmanager(*args, **kwargs)

class FixedProteinFetcher:
    """修复的蛋白质数据获取器"""
    
    def __init__(self, delay: float = 2.0, max_retries: int = 3):
        self.setup_directories()
        self.delay = delay
        self.timeout = 45  # 增加超时时间
        self.page_size = 100  # 增加页大小，一次性获取更多数据
        self.max_retries = max_retries
        self.similar_timeout = 90  # 相似蛋白质API需要更长超时
        
        # 为相似蛋白质API创建专用session
        self.similar_session = requests.Session()
        self.similar_session.mount('https://', SSLAdapter())
        self.similar_session.headers.update({
            'Accept': 'application/json',
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
            'Referer': 'https://www.ebi.ac.uk/interpro/protein/UniProt/{accession}/similar_proteins/',
            'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
        })
    
    def setup_directories(self):
        """设置目录结构"""
        for directory in ['data/uniprot', 'data/interpro', 'data/similar']:
            os.makedirs(directory, exist_ok=True)
    
    def fetch_with_retry(self, url: str, verify_ssl: bool = True, is_similar: bool = False) -> Optional[requests.Response]:
        """带重试的请求（针对网络问题优化）"""
        for attempt in range(self.max_retries):
            try:
                current_timeout = self.similar_timeout if is_similar else self.timeout
                
                # 对于相似蛋白质API，使用更长超时和verify=False
                if is_similar:
                    response = requests.get(
                        url, 
                        timeout=current_timeout, 
                        verify=False,
                        headers={'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'}
                    )
                else:
                    response = requests.get(
                        url, 
                        timeout=current_timeout, 
                        verify=verify_ssl,
                        headers={'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'}
                    )
                
                if response.status_code == 200:
                    return response
                elif response.status_code == 429:
                    wait_time = (attempt + 1) * 5
                    print(f"  请求过于频繁，等待{wait_time}秒后重试...")
                    time.sleep(wait_time)
                elif response.status_code == 500:
                    print(f"  服务器内部错误(500)，不再重试此端点")
                    return response  # 直接返回，不再重试
                elif response.status_code == 502 or response.status_code == 503:
                    wait_time = (attempt + 1) * 8
                    print(f"  服务器暂时不可用({response.status_code})，等待{wait_time}秒后重试...")
                    time.sleep(wait_time)
                else:
                    print(f"  尝试 {attempt+1}/{self.max_retries} 失败: 状态码 {response.status_code}")
                    if attempt < self.max_retries - 1:
                        wait_time = self.delay * (attempt + 1)
                        time.sleep(wait_time)
                        
            except requests.exceptions.Timeout:
                wait_time = (attempt + 1) * 5
                print(f"  尝试 {attempt+1}/{self.max_retries} 超时，等待{wait_time}秒后重试...")
                time.sleep(wait_time)
            except requests.exceptions.ConnectionError as e:
                wait_time = (attempt + 1) * 3
                print(f"  尝试 {attempt+1}/{self.max_retries} 连接错误，等待{wait_time}秒后重试: {str(e)[:100]}")
                time.sleep(wait_time)
            except Exception as e:
                print(f"  尝试 {attempt+1}/{self.max_retries} 失败: {type(e).__name__}: {str(e)[:100]}")
                if attempt < self.max_retries - 1:
                    wait_time = self.delay * (attempt + 1)
                    time.sleep(wait_time)
        
        print(f"  ❌ 所有重试都失败")
        return None
    
    def fetch_uniprot(self, accession: str) -> Tuple[Optional[Dict], Optional[str]]:
        """获取UniProt数据，返回(数据, 文件路径)"""
        print(f"[1/3] 获取UniProt数据: {accession}")
        
        url = f"https://rest.uniprot.org/uniprotkb/{accession}.json"
        
        response = self.fetch_with_retry(url, verify_ssl=True)
        if not response:
            print(f"  ❌ 获取失败")
            return None, None
        
        try:
            data = response.json()
            output_file = f"data/uniprot/{accession}.json"
            
            with open(output_file, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
            
            # 显示基本信息
            protein_name = data.get('uniProtkbId', '未知')
            organism = data.get('organism', {}).get('scientificName', '未知')
            seq_len = data.get('sequence', {}).get('length', '未知')
            print(f"  ✅ 成功: {protein_name} ({organism})，长度: {seq_len}")
            print(f"    保存: {output_file}")
            
            return data, output_file
            
        except Exception as e:
            print(f"  ❌ 解析失败: {e}")
            return None, None
    
    def fetch_interpro(self, accession: str) -> Tuple[Optional[Dict], Optional[str], Optional[str]]:
        """获取InterPro数据，返回(数据, 文件路径, IDA)"""
        print(f"[2/3] 获取InterPro数据: {accession}")
        
        # 尝试多个端点，优先使用wwwapi（已知可用）
        endpoints = [
            (f"https://www.ebi.ac.uk/interpro/wwwapi/protein/uniprot/{accession}", "wwwapi"),
            (f"https://www.ebi.ac.uk/interpro/api/protein/uniprot/{accession}", "api"),
            (f"https://www.ebi.ac.uk/interpro/api/protein/uniprot/{accession}?page_size=1", "api_simple")
        ]
        
        for url, endpoint_name in endpoints:
            print(f"  尝试端点: {endpoint_name}")
            response = self.fetch_with_retry(url, verify_ssl=False)
            
            if response and response.status_code == 200:
                try:
                    data = response.json()
                    output_file = f"data/interpro/{accession}.json"
                    
                    # 提取IDA
                    ida = None
                    if data.get('metadata'):
                        ida = data['metadata'].get('ida_accession')
                    
                    # 保存文件
                    with open(output_file, 'w', encoding='utf-8') as f:
                        json.dump(data, f, indent=2, ensure_ascii=False)
                    
                    if ida:
                        print(f"  ✅ 成功提取IDA: {ida[:20]}...")
                    else:
                        print(f"  ⚠️  成功但未找到IDA")
                    
                    print(f"    保存: {output_file}")
                    
                    # 显示统计信息
                    if data.get('metadata', {}).get('counters', {}).get('similar_proteins'):
                        similar_count = data['metadata']['counters']['similar_proteins']
                        print(f"    相似蛋白质总数: {similar_count:,}")
                    
                    return data, output_file, ida
                    
                except Exception as e:
                    print(f"  ❌ 解析失败: {e}")
                    continue
        
        print(f"  ❌ 所有端点都失败")
        return None, None, None
    
    def cleanup_old_checkpoints(self, accession: str):
        """清理旧的检查点文件"""
        checkpoint_file = f"data/similar/{accession}_checkpoint.txt"
        if os.path.exists(checkpoint_file):
            try:
                # 检查文件修改时间，如果超过1天则删除
                file_time = datetime.fromtimestamp(os.path.getmtime(checkpoint_file))
                if datetime.now() - file_time > timedelta(days=1):
                    print(f"  清理过期检查点文件 (超过1天)")
                    os.remove(checkpoint_file)
            except:
                pass
    
    def fetch_similar_with_session(self, url: str) -> Optional[requests.Response]:
        """使用专用session获取相似蛋白质数据（解决SSL和500错误）"""
        # 确保URL使用wwwapi端点，而不是api端点
        if "interpro/api/protein/UniProt/" in url:
            url = url.replace("interpro/api/protein/UniProt/", "interpro/wwwapi/protein/UniProt/")
            print(f"     ⚠️  自动转换URL为wwwapi端点")
        
        for attempt in range(self.max_retries):
            try:
                print(f"  └─ 尝试 {attempt + 1}/{self.max_retries}")
                print(f"     URL: {url[:80]}...")
                
                response = self.similar_session.get(url, timeout=self.similar_timeout, verify=False)
                
                if response.status_code == 200:
                    return response
                elif response.status_code == 429:
                    wait_time = (attempt + 1) * 5
                    print(f"     ⚠️  请求过于频繁，等待{wait_time}秒后重试...")
                    time.sleep(wait_time)
                elif response.status_code == 500:
                    wait_time = (attempt + 1) * 3
                    print(f"     ⚠️  服务器内部错误(500)，等待{wait_time}秒后重试...")
                    time.sleep(wait_time)
                elif response.status_code == 502 or response.status_code == 503:
                    wait_time = (attempt + 1) * 8
                    print(f"     ⚠️  服务器暂时不可用({response.status_code})，等待{wait_time}秒后重试...")
                    time.sleep(wait_time)
                else:
                    print(f"     ❌ 状态码: {response.status_code}")
                    if attempt < self.max_retries - 1:
                        wait_time = self.delay * (attempt + 1)
                        time.sleep(wait_time)
                        
            except requests.exceptions.Timeout:
                wait_time = (attempt + 1) * 5
                print(f"     ⚠️  请求超时，等待{wait_time}秒...")
                time.sleep(wait_time)
            except requests.exceptions.ConnectionError as e:
                wait_time = (attempt + 1) * 3
                print(f"     ⚠️  连接错误: {str(e)[:80]}... 等待{wait_time}秒后重试")
                time.sleep(wait_time)
            except Exception as e:
                print(f"     ❌ 错误: {type(e).__name__}: {str(e)[:80]}")
                if attempt < self.max_retries - 1:
                    wait_time = self.delay * (attempt + 1)
                    time.sleep(wait_time)
        
        print(f"     ❌ 所有重试都失败")
        return None
    
    def _convert_to_wwwapi(self, url: str) -> str:
        """将API URL转换为wwwapi端点"""
        if not url:
            return url
        
        # 多种可能的api端点模式
        patterns = [
            ("interpro/api/protein/UniProt/", "interpro/wwwapi/protein/UniProt/"),
            ("interpro/api/protein/UniProt", "interpro/wwwapi/protein/UniProt"),
        ]
        
        for pattern, replacement in patterns:
            if pattern in url:
                new_url = url.replace(pattern, replacement)
                print(f"     🔄 转换URL为wwwapi端点: {url[:60]}... -> {new_url[:60]}...")
                return new_url
        
        return url
    
    def fetch_similar(self, accession: str, ida: str, max_pages: Optional[int] = None) -> Tuple[List[str], Optional[str]]:
        """获取相似蛋白质数据，返回(accession列表, 文件路径)"""
        print(f"[3/3] 获取相似蛋白质数据: {accession}")
        
        if not ida:
            print("  ❌ 无IDA，跳过")
            return [], None
        
        # 创建输出文件
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        output_file = f"data/similar/{accession}_similar_{timestamp}.jsonl"
        checkpoint_file = f"data/similar/{accession}_checkpoint.txt"
        
        base_url = f"https://www.ebi.ac.uk/interpro/wwwapi/protein/UniProt/?ida={ida}&page_size={self.page_size}"
        
        # 更新Referer头
        self.similar_session.headers['Referer'] = f'https://www.ebi.ac.uk/interpro/protein/UniProt/{accession}/similar_proteins/'
        
        next_url = base_url
        page_num = 1
        total_count = 0
        collected = 0
        all_accessions = []
        
        # 读取检查点（如果存在）
        start_page = 1
        if os.path.exists(checkpoint_file):
            try:
                with open(checkpoint_file, 'r') as f:
                    start_page = int(f.read().strip()) + 1
                print(f"  发现检查点，从第 {start_page} 页继续")
            except:
                pass
        
        try:
            while next_url:
                if max_pages and page_num > max_pages:
                    print(f"\n  📛 达到最大页数限制: {max_pages}")
                    break
                
                # 如果从检查点恢复，跳过已获取的页
                if page_num < start_page:
                    print(f"  跳过第 {page_num} 页（已获取）")
                    # 需要获取next_url以便继续
                    if page_num == start_page - 1:
                        # 获取这一页只是为了得到下一页URL
                        response = self.fetch_similar_with_session(next_url)
                        if response and response.status_code == 200:
                            data = response.json()
                            next_url = data.get('next')
                            # 转换next_url为wwwapi端点
                            if next_url:
                                next_url = self._convert_to_wwwapi(next_url)
                            if page_num == 1:
                                total_count = data.get('count', 0)
                    page_num += 1
                    continue
                
                print(f"  第 {page_num} 页...", end="", flush=True)
                
                response = self.fetch_similar_with_session(next_url)
                if not response or response.status_code != 200:
                    print(f" ❌ 失败")
                    if response:
                        print(f"  状态码: {response.status_code}")
                    break
                
                data = response.json()
                
                # 第一页获取总数
                if page_num == 1:
                    total_count = data.get('count', 0)
                    print(f" 总记录: {total_count:,}")
                    if total_count == 0:
                        print("  ⚠️  没有相似蛋白质数据")
                        break
                else:
                    print(" ✅")
                
                # 提取并保存accession
                results = data.get('results', [])
                new_accessions = []
                for item in results:
                    metadata = item.get('metadata', {})
                    acc = metadata.get('accession')
                    if acc and acc not in all_accessions:
                        new_accessions.append(acc)
                        # 保存到JSONL
                        with open(output_file, 'a', encoding='utf-8') as f:
                            f.write(json.dumps({
                                "accession": acc,
                                "source_protein": accession,
                                "page": page_num,
                                "timestamp": datetime.now().isoformat()
                            }, ensure_ascii=False) + '\n')
                
                all_accessions.extend(new_accessions)
                collected += len(new_accessions)
                
                # 更新检查点
                with open(checkpoint_file, 'w') as f:
                    f.write(str(page_num))
                
                # 显示进度
                if total_count > 0:
                    progress = collected / total_count * 100
                    print(f"    本页获取: {len(results)} 条，新增: {len(new_accessions)} 条")
                    print(f"    累计: {collected:,}/{total_count:,} ({progress:.1f}%)")
                
                # 获取下一页，并转换为wwwapi端点
                next_url = data.get('next')
                if next_url:
                    next_url = self._convert_to_wwwapi(next_url)
                page_num += 1
                
                if next_url:
                    # 页面之间的延迟
                    wait_time = self.delay * 2 if page_num % 10 == 0 else self.delay
                    time.sleep(wait_time)
            
            print(f"\n  📊 相似蛋白质获取完成")
            print(f"    预期总数: {total_count:,} 条")
            print(f"    实际获取: {collected:,} 条")
            
            if total_count > 0:
                if collected == total_count:
                    print(f"    ✅ 获取全部数据!")
                    # 删除检查点文件
                    if os.path.exists(checkpoint_file):
                        os.remove(checkpoint_file)
                elif collected > 0:
                    completion_rate = collected / total_count * 100
                    print(f"    ⚠️  完成率: {completion_rate:.1f}%")
                    print(f"    可继续运行以获取剩余数据")
                    print(f"    检查点已保存: {checkpoint_file}")
            
            if collected > 0:
                print(f"    保存: {output_file}")
                return all_accessions, output_file
            else:
                print(f"    ⚠️  无数据")
                return [], None
                
        except KeyboardInterrupt:
            print(f"\n  ⏹️  用户中断")
            print(f"    已保存检查点，下次可从断点继续: {checkpoint_file}")
            return all_accessions, output_file
        except Exception as e:
            print(f"\n  ❌ 获取过程中出错: {e}")
            import traceback
            traceback.print_exc()
            return all_accessions, output_file
    
    def fetch_all(self, accession: str, max_pages: Optional[int] = None, skip_similar: bool = False) -> bool:
        """获取所有三种数据"""
        print(f"\n🔬 获取蛋白质 {accession} 的数据")
        print("-" * 60)
        
        start_time = time.time()
        
        # 1. UniProt数据
        uniprot_data, uniprot_file = self.fetch_uniprot(accession)
        if not uniprot_file:
            print("❌ UniProt数据获取失败，停止处理")
            return False
        
        time.sleep(self.delay)
        
        # 2. InterPro数据
        interpro_data, interpro_file, ida = self.fetch_interpro(accession)
        if not interpro_file:
            print("⚠️  InterPro数据获取失败，继续处理相似蛋白质（如果有IDA）")
        
        time.sleep(self.delay)
        
        # 3. 相似蛋白质数据
        similar_accessions = []
        similar_file = None
        if ida and not skip_similar:
            similar_accessions, similar_file = self.fetch_similar(accession, ida, max_pages)
        elif ida and skip_similar:
            print("⏭️  跳过相似蛋白质数据获取（用户要求）")
            print(f"  提示: 相似蛋白质总数: {interpro_data.get('metadata', {}).get('counters', {}).get('similar_proteins', 0):,} 条")
        else:
            print("⚠️  无IDA，跳过相似蛋白质数据获取")
        
        # 清理旧的检查点
        self.cleanup_old_checkpoints(accession)
        
        elapsed_time = time.time() - start_time
        
        # 总结
        print("-" * 60)
        print(f"📋 处理完成 (耗时: {elapsed_time:.1f}秒)")
        
        success = bool(uniprot_file or interpro_file or similar_file)
        if success:
            print("✅ 数据获取完成")
            if uniprot_file:
                print(f"   UniProt: {uniprot_file}")
            if interpro_file:
                print(f"   InterPro: {interpro_file}")
            if similar_file:
                print(f"   相似蛋白质: {similar_file} ({len(similar_accessions):,} 条)")
        else:
            print("❌ 数据获取失败")
        
        return success

def main():
    parser = argparse.ArgumentParser(
        description='获取蛋白质的三种数据（修复版，针对网络问题优化）',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  python fetch_protein_data_fixed.py Q99405
  python fetch_protein_data_fixed.py Q99405 --max-pages 10
  python fetch_protein_data_fixed.py --file accessions.txt
  
输出文件:
  data/uniprot/{accession}.json
  data/interpro/{accession}.json
  data/similar/{accession}_similar_*.jsonl
  data/similar/{accession}_checkpoint.txt (断点续传)

针对网络问题的优化:
1. 更长的超时时间 (45-90秒)
2. 更智能的重试机制 (5次重试)
3. 处理500/502/503错误
4. 改进的检查点系统
5. 更详细的错误日志
        """
    )
    
    parser.add_argument('accession', nargs='*', help='蛋白质ID')
    parser.add_argument('--file', help='从文件读取蛋白质ID列表')
    parser.add_argument('--max-pages', type=int, help='相似蛋白质最大页数')
    parser.add_argument('--delay', type=float, default=2.0, help='请求延迟（秒）')
    parser.add_argument('--retries', type=int, default=2, help='最大重试次数')
    parser.add_argument('--skip-similar', action='store_true', help='跳过相似蛋白质获取（当API不可用时）')
    
    args = parser.parse_args()
    
    # 确定蛋白质列表
    proteins = []
    
    if args.file:
        if os.path.exists(args.file):
            with open(args.file, 'r', encoding='utf-8') as f:
                for line in f:
                    line = line.strip()
                    if line and not line.startswith('#'):
                        proteins.append(line)
            print(f"📄 从文件读取 {len(proteins)} 个蛋白质")
        else:
            print(f"❌ 文件不存在: {args.file}")
            return 1
    elif args.accession:
        proteins = args.accession
    else:
        parser.print_help()
        return 1
    
    if not proteins:
        print("❌ 错误: 无蛋白质ID")
        return 1
    
    print(f"🔢 处理 {len(proteins)} 个蛋白质: {', '.join(proteins[:3])}{'...' if len(proteins) > 3 else ''}")
    print(f"⚙️  配置: 延迟={args.delay}秒, 重试次数={args.retries}")
    
    # 执行获取
    fetcher = FixedProteinFetcher(delay=args.delay, max_retries=args.retries)
    success_count = 0
    
    for i, accession in enumerate(proteins, 1):
        print(f"\n{'='*80}")
        print(f"[{i}/{len(proteins)}] 处理蛋白质: {accession}")
        print(f"{'='*80}")
        
        if fetcher.fetch_all(accession, args.max_pages, args.skip_similar):
            success_count += 1
        
        # 如果不是最后一个，等待一下
        if i < len(proteins):
            wait_time = args.delay * 4
            print(f"\n⏳ 等待{wait_time}秒，准备下一个蛋白质...")
            time.sleep(wait_time)
    
    # 最终总结
    print(f"\n{'='*80}")
    print(f"📊 批量处理完成")
    print(f"{'='*80}")
    print(f"✅ 成功: {success_count}/{len(proteins)} 个蛋白质")
    print(f"📁 文件保存在 data/ 目录下")
    print(f"{'='*80}")
    
    return 0 if success_count > 0 else 1

if __name__ == "__main__":
    sys.exit(main())
