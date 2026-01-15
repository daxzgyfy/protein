#!/usr/bin/env python3
"""
直接运行剩余JSON字段迁移
"""
import sys
sys.path.insert(0, '.')

from migrate_remaining_json import migrate_all_remaining_json

if __name__ == "__main__":
    print("直接运行剩余JSON字段迁移...")
    success = migrate_all_remaining_json()
    if success:
        print("迁移成功！")
        sys.exit(0)
    else:
        print("迁移失败！")
        sys.exit(1)
