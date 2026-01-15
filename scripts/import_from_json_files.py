#!/usr/bin/env python3
"""
从JSON文件直接导入数据到优化后的数据库结构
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

def import_uniprot_json(conn, filepath):
    """导入UniProt JSON文件"""
    if not os.path.exists(filepath):
        print(f"❌ 文件不存在: {filepath}")
        return False
    
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        accession = data.get('primaryAccession')
        if not accession:
            print(f"❌ 文件中未找到accession: {filepath}")
            return False
        
        print(f"📦 导入UniProt数据: {accession}")
        
        cursor = conn.cursor()
        
        # 1. 插入protein表基本信息
        entry_type = data.get('entryType', '')
        uniprot_id = data.get('uniProtkbId', '')
        annotation_score = data.get('annotationScore')
        protein_existence = data.get('proteinExistence', '')
        
        organism = data.get('organism', {})
        organism_name = organism.get('scientificName', '')
        taxon_id = organism.get('taxonId')
        
        protein_desc = data.get('proteinDescription', {})
        recommended_name = protein_desc.get('recommendedName', {})
        protein_name = recommended_name.get('fullName', {}).get('value', '')
        
        # 提取EC编号
        ec_numbers = []
        if recommended_name.get('ecNumbers'):
            for ec in recommended_name['ecNumbers']:
                ec_numbers.append(ec.get('value', ''))
        ec_number = ';'.join(ec_numbers) if ec_numbers else None
        
        # 提取基因名称
        genes = data.get('genes', [])
        gene_name = None
        if genes:
            gene_name_obj = genes[0].get('geneName')
            if gene_name_obj:
                gene_name = gene_name_obj.get('value', '')
        
        # 提取二级accession（作为JSON存储）
        secondary_accessions = data.get('secondaryAccessions', [])
        
        # 提取分类谱系
        lineage = organism.get('lineage', [])
        
        # 提取GO术语
        go_terms = []
        for cross_ref in data.get('uniProtKBCrossReferences', []):
            if cross_ref.get('database') == 'GO':
                go_id = cross_ref.get('id')
                props = cross_ref.get('properties', [])
                go_term = None
                for prop in props:
                    if prop.get('key') == 'GoTerm':
                        go_term = prop.get('value')
                        break
                if go_id:
                    go_terms.append({'id': go_id, 'name': go_term})
        
        # 提取蛋白质长度
        sequence_info = data.get('sequence', {})
        protein_length = sequence_info.get('length')
        
        # 提取蛋白质证据
        protein_evidence = None
        if 'entryAudit' in data:
            entry_audit = data['entryAudit']
            sequence_version = entry_audit.get('sequenceVersion')
            if sequence_version:
                protein_evidence = sequence_version
        
        # 判断是否为片段
        is_fragment = 0  # 默认为0
        # 可以从features中判断是否有"Fragment"特征
        
        # 判断是否在AlphaFold中
        in_alphafold = 0
        for cross_ref in data.get('uniProtKBCrossReferences', []):
            if cross_ref.get('database') == 'AlphaFoldDB':
                in_alphafold = 1
                break
        
        # 相似蛋白质数量，初始为0
        similar_proteins_count = 0
        
        # 插入protein表
        sql_protein = """
        INSERT INTO protein 
        (accession, entry_type, uniprot_id, annotation_score, protein_existence,
         organism_name, taxon_id, protein_name, function_summary, ec_number,
         gene_name, protein_length, protein_evidence, source_database,
         is_fragment, in_alphafold, similar_proteins_count, created_at, updated_at)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, NOW(), NOW())
        ON DUPLICATE KEY UPDATE 
            entry_type = VALUES(entry_type),
            uniprot_id = VALUES(uniprot_id),
            annotation_score = VALUES(annotation_score),
            protein_existence = VALUES(protein_existence),
            organism_name = VALUES(organism_name),
            taxon_id = VALUES(taxon_id),
            protein_name = VALUES(protein_name),
            function_summary = VALUES(function_summary),
            ec_number = VALUES(ec_number),
            gene_name = VALUES(gene_name),
            protein_length = VALUES(protein_length),
            protein_evidence = VALUES(protein_evidence),
            source_database = VALUES(source_database),
            is_fragment = VALUES(is_fragment),
            in_alphafold = VALUES(in_alphafold),
            similar_proteins_count = VALUES(similar_proteins_count),
            updated_at = NOW()
        """
        
        # 提取功能摘要
        function_summary = ''
        for comment in data.get('comments', []):
            if comment.get('commentType') == 'FUNCTION':
                texts = comment.get('texts', [])
                if texts:
                    function_summary = texts[0].get('value', '')[:500]  # 取前500字符
                    break
        
        cursor.execute(sql_protein, (
            accession, entry_type, uniprot_id, annotation_score, protein_existence,
            organism_name, taxon_id, protein_name, function_summary, ec_number,
            gene_name, protein_length, protein_evidence, 'UniProt',
            is_fragment, in_alphafold, similar_proteins_count
        ))
        
        # 2. 插入protein_sequence表
        if sequence_info:
            sequence = sequence_info.get('value', '')
            mol_weight = sequence_info.get('molWeight')
            crc64 = sequence_info.get('crc64', '')
            md5 = sequence_info.get('md5', '')
            
            sql_sequence = """
            INSERT INTO protein_sequence 
            (accession, sequence, length, mol_weight, crc64, md5)
            VALUES (%s, %s, %s, %s, %s, %s)
            ON DUPLICATE KEY UPDATE
                sequence = VALUES(sequence),
                length = VALUES(length),
                mol_weight = VALUES(mol_weight),
                crc64 = VALUES(crc64),
                md5 = VALUES(md5)
            """
            
            cursor.execute(sql_sequence, (
                accession, sequence, protein_length, mol_weight, crc64, md5
            ))
        
        # 3. 插入protein_comment表
        comments = data.get('comments', [])
        for comment in comments:
            comment_type = comment.get('commentType', '')
            texts = comment.get('texts', [])
            if texts:
                comment_text = ' '.join([t.get('value', '') for t in texts])
                if comment_text:
                    sql_comment = """
                    INSERT INTO protein_comment (accession, comment_type, comment_text, created_at)
                    VALUES (%s, %s, %s, NOW())
                    ON DUPLICATE KEY UPDATE comment_text = VALUES(comment_text)
                    """
                    cursor.execute(sql_comment, (accession, comment_type, comment_text))
        
        # 4. 插入protein_feature表
        features = data.get('features', [])
        for feature in features:
            feature_type = feature.get('type', '')
            location = feature.get('location', {})
            start = location.get('start', {}).get('value') if location else None
            end = location.get('end', {}).get('value') if location else None
            description = feature.get('description', '')
            feature_id = feature.get('featureId', '')
            
            ligand_info = feature.get('ligand', {})
            ligand_name = ligand_info.get('name', '')
            ligand_id = ligand_info.get('id', '')
            
            sql_feature = """
            INSERT INTO protein_feature 
            (accession, feature_type, start_position, end_position, description, 
             feature_id, ligand_name, ligand_id, created_at)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, NOW())
            ON DUPLICATE KEY UPDATE 
                description = VALUES(description),
                ligand_name = VALUES(ligand_name),
                ligand_id = VALUES(ligand_id)
            """
            cursor.execute(sql_feature, (
                accession, feature_type, start, end, description,
                feature_id, ligand_name, ligand_id
            ))
        
        # 5. 插入protein_reference表
        references = data.get('references', [])
        for ref in references:
            ref_number = ref.get('referenceNumber')
            citation = ref.get('citation', {})
            citation_id = citation.get('id', '')
            citation_type = citation.get('citationType', '')
            title = citation.get('title', '')
            authors = ', '.join(citation.get('authors', [])) if citation.get('authors') else ''
            journal = citation.get('journal', '')
            volume = citation.get('volume', '')
            first_page = citation.get('firstPage', '')
            last_page = citation.get('lastPage', '')
            pub_date = citation.get('publicationDate', '')
            
            # 提取PubMed和DOI
            pubmed_id = None
            doi = None
            for cross_ref in citation.get('citationCrossReferences', []):
                if cross_ref.get('database') == 'PubMed':
                    pubmed_id = cross_ref.get('id')
                elif cross_ref.get('database') == 'DOI':
                    doi = cross_ref.get('id')
            
            sql_reference = """
            INSERT INTO protein_reference 
            (accession, reference_number, citation_id, citation_type, title,
             authors, journal, volume, first_page, last_page, publication_date,
             pubmed_id, doi, created_at)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, NOW())
            ON DUPLICATE KEY UPDATE
                title = VALUES(title),
                authors = VALUES(authors),
                journal = VALUES(journal),
                volume = VALUES(volume),
                first_page = VALUES(first_page),
                last_page = VALUES(last_page),
                publication_date = VALUES(publication_date),
                pubmed_id = VALUES(pubmed_id),
                doi = VALUES(doi)
            """
            cursor.execute(sql_reference, (
                accession, ref_number, citation_id, citation_type, title,
                authors, journal, volume, first_page, last_page, pub_date,
                pubmed_id, doi
            ))
        
        # 6. 插入protein_keyword表
        keywords = data.get('keywords', [])
        for keyword in keywords:
            keyword_id = keyword.get('id', '')
            keyword_name = keyword.get('name', '')
            keyword_category = keyword.get('category', '')
            
            sql_keyword = """
            INSERT INTO protein_keyword 
            (accession, keyword_id, keyword_name, keyword_category, created_at)
            VALUES (%s, %s, %s, %s, NOW())
            ON DUPLICATE KEY UPDATE
                keyword_name = VALUES(keyword_name),
                keyword_category = VALUES(keyword_category)
            """
            cursor.execute(sql_keyword, (accession, keyword_id, keyword_name, keyword_category))
        
        # 7. 插入protein_cross_reference表，并提取InterPro条目
        cross_refs = data.get('uniProtKBCrossReferences', [])
        for cross_ref in cross_refs:
            database_name = cross_ref.get('database', '')
            database_id = cross_ref.get('id', '')
            
            # 提取描述信息
            description_parts = []
            properties = cross_ref.get('properties', [])
            for prop in properties:
                description_parts.append(f"{prop.get('key')}: {prop.get('value')}")
            description = '; '.join(description_parts) if description_parts else None
            
            sql_cross_ref = """
            INSERT INTO protein_cross_reference 
            (accession, database_name, database_id, description, created_at)
            VALUES (%s, %s, %s, %s, NOW())
            ON DUPLICATE KEY UPDATE description = VALUES(description)
            """
            cursor.execute(sql_cross_ref, (accession, database_name, database_id, description))
            
            # 如果是InterPro条目，插入interpro_entry和protein_interpro_mapping
            if database_name == 'InterPro':
                # 提取InterPro条目名称
                entry_name = None
                for prop in properties:
                    if prop.get('key') == 'EntryName':
                        entry_name = prop.get('value')
                        break
                
                # 插入interpro_entry表
                sql_entry = """
                INSERT INTO interpro_entry 
                (entry_id, name, entry_type, description)
                VALUES (%s, %s, %s, %s)
                ON DUPLICATE KEY UPDATE
                    name = VALUES(name),
                    entry_type = VALUES(entry_type),
                    description = VALUES(description)
                """
                # 这里entry_type未知，设为NULL
                cursor.execute(sql_entry, (database_id, entry_name, None, None))
                
                # 插入protein_interpro_mapping表
                sql_mapping = """
                INSERT INTO protein_interpro_mapping (accession, entry_id)
                VALUES (%s, %s)
                ON DUPLICATE KEY UPDATE accession = accession
                """
                cursor.execute(sql_mapping, (accession, database_id))
        
        # 8. 插入protein_go_term表（从UniProt的交叉引用中提取GO术语）
        for go_term in go_terms:
            go_id = go_term.get('id')
            go_name = go_term.get('name', '')
            
            # 解析GO类别
            go_category = None
            if go_id and go_name:
                if go_name.startswith('F:'):
                    go_category = 'F'
                elif go_name.startswith('P:'):
                    go_category = 'P'
                elif go_name.startswith('C:'):
                    go_category = 'C'
            
            sql_go = """
            INSERT INTO protein_go_term 
            (accession, go_id, go_name, go_category, source, created_at)
            VALUES (%s, %s, %s, %s, 'UniProt', NOW())
            ON DUPLICATE KEY UPDATE
                go_name = VALUES(go_name),
                go_category = VALUES(go_category),
                source = VALUES(source)
            """
            cursor.execute(sql_go, (accession, go_id, go_name, go_category))
        
        # 9. 插入protein_secondary_accession表
        for idx, sec_acc in enumerate(secondary_accessions):
            sql_sec_acc = """
            INSERT INTO protein_secondary_accession 
            (accession, secondary_accession, order_index, created_at)
            VALUES (%s, %s, %s, NOW())
            ON DUPLICATE KEY UPDATE order_index = VALUES(order_index)
            """
            cursor.execute(sql_sec_acc, (accession, sec_acc, idx))
        
        # 10. 插入protein_lineage表（从UniProt的organism.lineage）
        for idx, taxon_name in enumerate(lineage):
            # 尝试推断分类等级
            taxon_rank = None
            lower_name = taxon_name.lower()
            if 'kingdom' in lower_name or '界' in lower_name:
                taxon_rank = 'kingdom'
            elif 'phylum' in lower_name or '门' in lower_name:
                taxon_rank = 'phylum'
            elif 'class' in lower_name or '纲' in lower_name:
                taxon_rank = 'class'
            elif 'order' in lower_name or '目' in lower_name:
                taxon_rank = 'order'
            elif 'family' in lower_name or '科' in lower_name:
                taxon_rank = 'family'
            elif 'genus' in lower_name or '属' in lower_name:
                taxon_rank = 'genus'
            elif 'species' in lower_name or '种' in lower_name:
                taxon_rank = 'species'
            
            sql_lineage = """
            INSERT INTO protein_lineage 
            (accession, taxon_name, taxon_rank, order_index, created_at)
            VALUES (%s, %s, %s, %s, NOW())
            ON DUPLICATE KEY UPDATE
                taxon_rank = VALUES(taxon_rank),
                order_index = VALUES(order_index)
            """
            cursor.execute(sql_lineage, (accession, taxon_name, taxon_rank, idx))
        
        print(f"  ✅ 导入UniProt数据完成: {accession}")
        return True
        
    except Exception as e:
        print(f"  ❌ 导入UniProt数据失败: {e}")
        import traceback
        traceback.print_exc()
        return False

def import_interpro_json(conn, filepath):
    """导入InterPro JSON文件"""
    if not os.path.exists(filepath):
        print(f"❌ 文件不存在: {filepath}")
        return False
    
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        metadata = data.get('metadata', {})
        accession = metadata.get('accession')
        if not accession:
            # 尝试从文件名提取
            filename = os.path.basename(filepath)
            accession = filename.replace('.json', '')
        
        print(f"🧬 导入InterPro数据: {accession}")
        
        cursor = conn.cursor()
        
        # 1. 插入interpro_entry表和protein_interpro_mapping表
        entries = data.get('entries', [])
        for entry in entries:
            entry_id = entry.get('accession')
            entry_name = entry.get('name', {}).get('name')
            entry_type = entry.get('type')
            description = entry.get('description', {}).get('text')
            
            if entry_id:
                # 插入interpro_entry表
                sql_entry = """
                INSERT INTO interpro_entry 
                (entry_id, name, entry_type, description)
                VALUES (%s, %s, %s, %s)
                ON DUPLICATE KEY UPDATE
                    name = VALUES(name),
                    entry_type = VALUES(entry_type),
                    description = VALUES(description)
                """
                cursor.execute(sql_entry, (entry_id, entry_name, entry_type, description))
                
                # 插入protein_interpro_mapping表
                sql_mapping = """
                INSERT INTO protein_interpro_mapping (accession, entry_id)
                VALUES (%s, %s)
                ON DUPLICATE KEY UPDATE accession = accession
                """
                cursor.execute(sql_mapping, (accession, entry_id))
        
        # 2. 插入protein_go_term表（从InterPro的metadata.go_terms）
        go_terms = metadata.get('go_terms', [])
        for go_term in go_terms:
            go_id = go_term.get('identifier')
            go_name = go_term.get('name', '')
            category = go_term.get('category', {})
            go_category = category.get('code')  # F, P, C
            
            if go_id:
                sql_go = """
                INSERT INTO protein_go_term 
                (accession, go_id, go_name, go_category, source, created_at)
                VALUES (%s, %s, %s, %s, 'InterPro', NOW())
                ON DUPLICATE KEY UPDATE
                    go_name = VALUES(go_name),
                    go_category = VALUES(go_category),
                    source = VALUES(source)
                """
                cursor.execute(sql_go, (accession, go_id, go_name, go_category))
        
        # 3. 更新protein表的similar_proteins_count
        counters = metadata.get('counters', {})
        similar_count = counters.get('similar_proteins', 0)
        
        if similar_count > 0:
            sql_update = """
            UPDATE protein 
            SET similar_proteins_count = %s, updated_at = NOW()
            WHERE accession = %s
            """
            cursor.execute(sql_update, (similar_count, accession))
        
        print(f"  ✅ 导入InterPro数据完成: {accession}")
        return True
        
    except Exception as e:
        print(f"  ❌ 导入InterPro数据失败: {e}")
        import traceback
        traceback.print_exc()
        return False

def import_all_json_files():
    """导入所有JSON文件"""
    print("🚀 开始从JSON文件导入数据到数据库")
    
    conn = get_connection()
    if not conn:
        return False
    
    try:
        # 导入UniProt文件
        uniprot_dir = "data/uniprot"
        if os.path.exists(uniprot_dir):
            print(f"\n📁 导入UniProt文件从: {uniprot_dir}")
            uniprot_files = [f for f in os.listdir(uniprot_dir) if f.endswith('.json')]
            
            for filename in uniprot_files:
                filepath = os.path.join(uniprot_dir, filename)
                import_uniprot_json(conn, filepath)
                conn.commit()
        
        # 导入InterPro文件
        interpro_dir = "data/interpro"
        if os.path.exists(interpro_dir):
            print(f"\n📁 导入InterPro文件从: {interpro_dir}")
            interpro_files = [f for f in os.listdir(interpro_dir) if f.endswith('.json')]
            
            for filename in interpro_files:
                filepath = os.path.join(interpro_dir, filename)
                import_interpro_json(conn, filepath)
                conn.commit()
        
        print("\n✅ 所有JSON文件导入完成")
        return True
        
    except Exception as e:
        print(f"❌ 导入过程出错: {e}")
        conn.rollback()
        return False
    finally:
        conn.close()

def import_similar_data():
    """导入相似蛋白质数据"""
    print("\n📁 导入相似蛋白质数据")
    print("=" * 60)
    
    # 调用现有的import_similar_data.py脚本
    os.system("python import_similar_data.py --no-skip-existing")

def main():
    parser = argparse.ArgumentParser(
        description='从JSON文件直接导入数据到优化后的数据库结构',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  python import_from_json_files.py              # 导入所有JSON文件
  python import_from_json_files.py --skip-similar  # 跳过相似蛋白质数据导入
  
步骤:
  1. 从data/uniprot/导入UniProt数据
  2. 从data/interpro/导入InterPro数据
  3. 从data/similar/导入相似蛋白质数据（可选）
        """
    )
    
    parser.add_argument('--skip-similar', action='store_true', help='跳过相似蛋白质数据导入')
    
    args = parser.parse_args()
    
    print("=" * 80)
    print("从JSON文件直接导入数据到优化后的数据库结构")
    print("=" * 80)
    
    # 导入UniProt和InterPro数据
    if import_all_json_files():
        print("\n✅ UniProt和InterPro数据导入成功")
    else:
        print("\n❌ UniProt和InterPro数据导入失败")
        return 1
    
    # 导入相似蛋白质数据
    if not args.skip_similar:
        import_similar_data()
    else:
        print("\n⏭️  跳过相似蛋白质数据导入")
    
    print("\n" + "=" * 80)
    print("导入完成")
    print("=" * 80)
    
    return 0

if __name__ == "__main__":
    import sys
    sys.exit(main())
