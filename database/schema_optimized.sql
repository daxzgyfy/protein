-- Protein_new 数据库优化版DDL
-- 目标：完全结构化存储，移除JSON冗余字段
-- 创建日期：2026年1月15日

-- 1. 蛋白质基本信息表（移除JSON字段）
CREATE TABLE IF NOT EXISTS `protein` (
  `accession` varchar(20) COLLATE utf8mb4_unicode_ci NOT NULL,
  `entry_type` varchar(100) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `uniprot_id` varchar(50) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `annotation_score` float DEFAULT NULL,
  `protein_existence` varchar(100) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `organism_name` varchar(255) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `taxon_id` int DEFAULT NULL,
  `protein_name` text COLLATE utf8mb4_unicode_ci,
  `function_summary` text COLLATE utf8mb4_unicode_ci,
  `ec_number` varchar(100) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `gene_name` varchar(100) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `protein_length` int DEFAULT NULL,
  `protein_evidence` int DEFAULT NULL,
  `source_database` varchar(50) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `is_fragment` tinyint(1) DEFAULT NULL,
  `in_alphafold` tinyint(1) DEFAULT NULL,
  `similar_proteins_count` int DEFAULT NULL,
  `created_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`accession`),
  KEY `idx_taxon` (`taxon_id`),
  KEY `idx_organism` (`organism_name`(100)),
  KEY `idx_entry_type` (`entry_type`),
  KEY `idx_uniprot_id` (`uniprot_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 2. 蛋白质序列表（保持不变）
CREATE TABLE IF NOT EXISTS `protein_sequence` (
  `accession` varchar(20) COLLATE utf8mb4_unicode_ci NOT NULL,
  `sequence` longtext COLLATE utf8mb4_unicode_ci,
  `length` int DEFAULT NULL,
  `mol_weight` int DEFAULT NULL,
  `crc64` varchar(32) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `md5` varchar(32) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  PRIMARY KEY (`accession`),
  KEY `idx_length` (`length`),
  CONSTRAINT `protein_sequence_ibfk_1` FOREIGN KEY (`accession`) REFERENCES `protein` (`accession`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 3. 蛋白质注释表（UniProt comments）
CREATE TABLE IF NOT EXISTS `protein_comment` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `accession` varchar(20) COLLATE utf8mb4_unicode_ci NOT NULL,
  `comment_type` varchar(50) COLLATE utf8mb4_unicode_ci NOT NULL,
  `comment_text` text COLLATE utf8mb4_unicode_ci,
  `created_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_accession` (`accession`),
  KEY `idx_comment_type` (`comment_type`),
  CONSTRAINT `protein_comment_ibfk_1` FOREIGN KEY (`accession`) REFERENCES `protein` (`accession`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 4. 蛋白质特征表（UniProt features）
CREATE TABLE IF NOT EXISTS `protein_feature` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `accession` varchar(20) COLLATE utf8mb4_unicode_ci NOT NULL,
  `feature_type` varchar(50) COLLATE utf8mb4_unicode_ci NOT NULL,
  `start_position` int DEFAULT NULL,
  `end_position` int DEFAULT NULL,
  `description` text COLLATE utf8mb4_unicode_ci,
  `feature_id` varchar(100) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `ligand_name` varchar(200) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `ligand_id` varchar(100) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `created_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_accession` (`accession`),
  KEY `idx_feature_type` (`feature_type`),
  KEY `idx_start_end` (`start_position`, `end_position`),
  CONSTRAINT `protein_feature_ibfk_1` FOREIGN KEY (`accession`) REFERENCES `protein` (`accession`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 5. 蛋白质参考文献表
CREATE TABLE IF NOT EXISTS `protein_reference` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `accession` varchar(20) COLLATE utf8mb4_unicode_ci NOT NULL,
  `reference_number` int DEFAULT NULL,
  `citation_id` varchar(50) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `citation_type` varchar(50) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `title` text COLLATE utf8mb4_unicode_ci,
  `authors` text COLLATE utf8mb4_unicode_ci,
  `journal` varchar(255) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `volume` varchar(50) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `first_page` varchar(20) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `last_page` varchar(20) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `publication_date` varchar(50) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `pubmed_id` varchar(20) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `doi` varchar(100) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `created_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_accession` (`accession`),
  KEY `idx_pubmed` (`pubmed_id`),
  CONSTRAINT `protein_reference_ibfk_1` FOREIGN KEY (`accession`) REFERENCES `protein` (`accession`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 6. 蛋白质关键词表
CREATE TABLE IF NOT EXISTS `protein_keyword` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `accession` varchar(20) COLLATE utf8mb4_unicode_ci NOT NULL,
  `keyword_id` varchar(20) COLLATE utf8mb4_unicode_ci NOT NULL,
  `keyword_name` varchar(255) COLLATE utf8mb4_unicode_ci NOT NULL,
  `keyword_category` varchar(100) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `created_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_accession_keyword` (`accession`, `keyword_id`),
  KEY `idx_accession` (`accession`),
  KEY `idx_keyword_id` (`keyword_id`),
  KEY `idx_keyword_name` (`keyword_name`),
  CONSTRAINT `protein_keyword_ibfk_1` FOREIGN KEY (`accession`) REFERENCES `protein` (`accession`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 7. 蛋白质交叉引用表（外部数据库链接）
CREATE TABLE IF NOT EXISTS `protein_cross_reference` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `accession` varchar(20) COLLATE utf8mb4_unicode_ci NOT NULL,
  `database_name` varchar(50) COLLATE utf8mb4_unicode_ci NOT NULL,
  `database_id` varchar(100) COLLATE utf8mb4_unicode_ci NOT NULL,
  `description` text COLLATE utf8mb4_unicode_ci,
  `created_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_accession_db` (`accession`, `database_name`, `database_id`),
  KEY `idx_accession` (`accession`),
  KEY `idx_database` (`database_name`),
  KEY `idx_database_id` (`database_id`),
  CONSTRAINT `protein_cross_reference_ibfk_1` FOREIGN KEY (`accession`) REFERENCES `protein` (`accession`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 8. InterPro条目表（保持不变）
CREATE TABLE IF NOT EXISTS `interpro_entry` (
  `entry_id` varchar(20) COLLATE utf8mb4_unicode_ci NOT NULL,
  `name` varchar(255) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `entry_type` varchar(50) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `description` text COLLATE utf8mb4_unicode_ci,
  PRIMARY KEY (`entry_id`),
  KEY `idx_entry_type` (`entry_type`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 9. 蛋白质-InterPro映射表（保持不变）
CREATE TABLE IF NOT EXISTS `protein_interpro_mapping` (
  `accession` varchar(20) COLLATE utf8mb4_unicode_ci NOT NULL,
  `entry_id` varchar(20) COLLATE utf8mb4_unicode_ci NOT NULL,
  PRIMARY KEY (`accession`,`entry_id`),
  KEY `idx_entry` (`entry_id`),
  CONSTRAINT `protein_interpro_mapping_ibfk_1` FOREIGN KEY (`accession`) REFERENCES `protein` (`accession`) ON DELETE CASCADE,
  CONSTRAINT `protein_interpro_mapping_ibfk_2` FOREIGN KEY (`entry_id`) REFERENCES `interpro_entry` (`entry_id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 10. GO术语表（InterPro GO terms）
CREATE TABLE IF NOT EXISTS `protein_go_term` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `accession` varchar(20) COLLATE utf8mb4_unicode_ci NOT NULL,
  `go_id` varchar(20) COLLATE utf8mb4_unicode_ci NOT NULL,
  `go_name` text COLLATE utf8mb4_unicode_ci,
  `go_category` varchar(5) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `source` varchar(50) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `created_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_accession_go` (`accession`, `go_id`),
  KEY `idx_accession` (`accession`),
  KEY `idx_go_id` (`go_id`),
  KEY `idx_go_category` (`go_category`),
  CONSTRAINT `protein_go_term_ibfk_1` FOREIGN KEY (`accession`) REFERENCES `protein` (`accession`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 11. 蛋白质二级accession表
CREATE TABLE IF NOT EXISTS `protein_secondary_accession` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `accession` varchar(20) COLLATE utf8mb4_unicode_ci NOT NULL,
  `secondary_accession` varchar(20) COLLATE utf8mb4_unicode_ci NOT NULL,
  `order_index` int DEFAULT NULL,
  `created_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_accession_secondary` (`accession`, `secondary_accession`),
  KEY `idx_accession` (`accession`),
  KEY `idx_secondary_accession` (`secondary_accession`),
  CONSTRAINT `protein_secondary_accession_ibfk_1` FOREIGN KEY (`accession`) REFERENCES `protein` (`accession`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 12. 蛋白质分类谱系表
CREATE TABLE IF NOT EXISTS `protein_lineage` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `accession` varchar(20) COLLATE utf8mb4_unicode_ci NOT NULL,
  `taxon_name` varchar(255) COLLATE utf8mb4_unicode_ci NOT NULL,
  `taxon_rank` varchar(50) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `order_index` int DEFAULT NULL,
  `created_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_accession` (`accession`),
  KEY `idx_taxon_name` (`taxon_name`),
  CONSTRAINT `protein_lineage_ibfk_1` FOREIGN KEY (`accession`) REFERENCES `protein` (`accession`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 13. 相似蛋白质简化表（保持不变）
CREATE TABLE IF NOT EXISTS `similar_protein_simple` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `source_uniprot` varchar(20) COLLATE utf8mb4_unicode_ci NOT NULL,
  `similar_uniprot` varchar(20) COLLATE utf8mb4_unicode_ci NOT NULL,
  `created_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_similar_simple` (`source_uniprot`,`similar_uniprot`),
  KEY `idx_source_uniprot` (`source_uniprot`),
  KEY `idx_similar_uniprot` (`similar_uniprot`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 12. 数据完整性检查视图（更新版）
CREATE OR REPLACE VIEW `protein_data_completeness` AS
SELECT 
  `p`.`accession` AS `accession`,
  `p`.`entry_type` AS `entry_type`,
  `p`.`organism_name` AS `organism_name`,
  `p`.`annotation_score` AS `annotation_score`,
  (CASE WHEN (`ps`.`sequence` IS NOT NULL) THEN 1 ELSE 0 END) AS `has_sequence`,
  (SELECT COUNT(0) FROM `protein_interpro_mapping` WHERE (`protein_interpro_mapping`.`accession` = `p`.`accession`)) AS `interpro_count`,
  (SELECT COUNT(0) FROM `similar_protein_simple` WHERE (`similar_protein_simple`.`source_uniprot` = `p`.`accession`)) AS `similar_count`,
  `p`.`similar_proteins_count` AS `total_similar_count`,
  (SELECT COUNT(0) FROM `protein_comment` WHERE (`protein_comment`.`accession` = `p`.`accession`)) AS `comment_count`,
  (SELECT COUNT(0) FROM `protein_feature` WHERE (`protein_feature`.`accession` = `p`.`accession`)) AS `feature_count`,
  (SELECT COUNT(0) FROM `protein_reference` WHERE (`protein_reference`.`accession` = `p`.`accession`)) AS `reference_count`,
  (SELECT COUNT(0) FROM `protein_keyword` WHERE (`protein_keyword`.`accession` = `p`.`accession`)) AS `keyword_count`
FROM 
  (`protein` `p` LEFT JOIN `protein_sequence` `ps` ON ((`p`.`accession` = `ps`.`accession`)));

-- 存储过程：迁移现有数据（从JSON字段提取到新表）
DELIMITER $$

CREATE PROCEDURE IF NOT EXISTS `migrate_protein_data`()
BEGIN
  DECLARE done INT DEFAULT FALSE;
  DECLARE v_accession VARCHAR(20);
  DECLARE v_uniprot_data JSON;
  DECLARE v_interpro_data JSON;
  DECLARE cur CURSOR FOR SELECT accession, uniprot_data, interpro_data FROM protein WHERE uniprot_data IS NOT NULL;
  DECLARE CONTINUE HANDLER FOR NOT FOUND SET done = TRUE;
  
  OPEN cur;
  
  read_loop: LOOP
    FETCH cur INTO v_accession, v_uniprot_data, v_interpro_data;
    IF done THEN
      LEAVE read_loop;
    END IF;
    
    -- 这里可以添加JSON解析和插入到新表的逻辑
    -- 由于JSON解析复杂，建议使用Python脚本进行迁移
    
  END LOOP;
  
  CLOSE cur;
END$$

DELIMITER ;

-- 索引优化建议（全文索引需要分开创建，一次只能创建一个）
-- ALTER TABLE `protein_comment` ADD FULLTEXT KEY `ft_comment_text` (`comment_text`);
-- ALTER TABLE `protein_reference` ADD FULLTEXT KEY `ft_title` (`title`);
-- ALTER TABLE `protein_reference` ADD FULLTEXT KEY `ft_authors` (`authors`);

-- 删除原有JSON字段的SQL（在数据迁移完成后执行）
-- ALTER TABLE `protein` DROP COLUMN `uniprot_data`, DROP COLUMN `interpro_data`;

-- 注释说明
-- 1. 此优化版DDL完全移除了JSON字段，实现纯结构化存储
-- 2. 所有相关数据都提取到专门的表中
-- 3. 保持了外键约束和数据一致性
-- 4. 添加了适当的索引优化查询性能
-- 5. 需要先迁移现有数据，再删除JSON字段
