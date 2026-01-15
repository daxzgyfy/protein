#!/usr/bin/env python3
"""
直接运行迁移脚本，无需交互
"""
import sys
sys.path.insert(0, '.')

from migrate_to_optimized import migrate_all_proteins

if __name__ == "__main__":
    print("直接运行迁移...")
    success = migrate_all_proteins()
    if success:
        print("迁移成功！")
        sys.exit(0)
    else:
        print("迁移失败！")
        sys.exit(1)
