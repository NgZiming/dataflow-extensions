#!/usr/bin/env python3
"""
删除 S3 指定前缀下的所有文件

使用 dataflow.utils.s3_plugin 中的函数实现。

用法：
    python delete_s3_prefix.py --endpoint <endpoint> --ak <ak> --sk <sk> --prefix <s3_prefix>
    python delete_s3_prefix.py --endpoint <endpoint> --ak <ak> --sk <sk> --prefix <s3_prefix> --dry-run

示例：
    python delete_s3_prefix.py --endpoint http://s3.example.com --ak YOUR_AK --sk YOUR_SK --prefix s3://pedia-doc-ai/wuziming/seal-clean-flow/v5/00000004/
"""

import argparse
import sys
from typing import List

try:
    from dataflow.utils.s3_plugin import get_s3_client, split_s3_path, list_s3_objects_detailed
except ImportError as e:
    print(f"Error: Cannot import from dataflow.utils.s3_plugin: {e}")
    print("Please install open-dataflow: pip install open-dataflow")
    sys.exit(1)


def list_all_objects(endpoint: str, ak: str, sk: str, s3_path: str) -> List[str]:
    """
    列出指定 S3 路径下的所有对象
    
    Args:
        endpoint: S3 端点
        ak: Access Key
        sk: Secret Key
        s3_path: S3 路径（如 s3://bucket/prefix/）
    
    Returns:
        对象键列表
    """
    client = get_s3_client(endpoint, ak, sk)
    objects = []
    
    for s3_obj_path, metadata in list_s3_objects_detailed(
        client, s3_path, recursive=True, is_prefix=True, limit=0
    ):
        # 提取对象键（去掉 s3://bucket/ 前缀）
        bucket, key = split_s3_path(s3_obj_path)
        if key:
            objects.append(key)
    
    return objects


def delete_objects(endpoint: str, ak: str, sk: str, bucket: str, keys: List[str]) -> int:
    """
    批量删除 S3 对象
    
    Args:
        endpoint: S3 端点
        ak: Access Key
        sk: Secret Key
        bucket: 桶名
        keys: 要删除的对象键列表
    
    Returns:
        实际删除的数量
    """
    client = get_s3_client(endpoint, ak, sk)
    deleted_count = 0
    max_batch = 1000  # S3 API 限制
    
    for i in range(0, len(keys), max_batch):
        batch = keys[i:i + max_batch]
        delete_request = {
            "Objects": [{"Key": key} for key in batch],
            "Quiet": False,
        }
        
        try:
            result = client.delete_objects(Bucket=bucket, Delete=delete_request)
            deleted = len(result.get("Deleted", []))
            deleted_count += deleted
            
            if deleted > 0:
                print(f"  已删除 {deleted} 个对象 (批次 {i//max_batch + 1})")
            
            # 检查是否有错误
            errors = result.get("Errors", [])
            if errors:
                print(f"  警告：{len(errors)} 个对象删除失败")
                for error in errors[:5]:
                    print(f"    - {error.get('Key')}: {error.get('Message')}")
        
        except Exception as e:
            print(f"  错误：删除批次失败：{e}")
            continue
    
    return deleted_count


def delete_s3_prefix(
    endpoint: str,
    ak: str,
    sk: str,
    prefix: str,
    dry_run: bool = False,
) -> int:
    """
    删除 S3 指定前缀下的所有文件
    
    Args:
        endpoint: S3 端点
        ak: 访问密钥
        sk: 秘密密钥
        prefix: S3 前缀（如 s3://bucket/path/to/prefix/）
        dry_run: 是否只预览不实际删除
    
    Returns:
        删除的文件数量
    """
    # 解析 S3 路径
    bucket, s3_prefix = split_s3_path(prefix)
    if not bucket:
        print(f"错误：无效的 S3 路径：{prefix}")
        return -1
    
    # 确保 prefix 以 / 结尾
    if s3_prefix and not s3_prefix.endswith("/"):
        s3_prefix += "/"
    
    print(f"Bucket: {bucket}")
    print(f"Prefix: {s3_prefix}")
    print()
    
    # 列出所有对象
    print("正在列出对象...")
    objects = list_all_objects(endpoint, ak, sk, prefix)
    print(f"找到 {len(objects)} 个对象")
    print()
    
    if not objects:
        print("没有需要删除的对象")
        return 0
    
    # 显示前 10 个对象
    print("前 10 个对象:")
    for key in objects[:10]:
        print(f"  - {key}")
    if len(objects) > 10:
        print(f"  ... 还有 {len(objects) - 10} 个")
    print()
    
    if dry_run:
        print("[DRY RUN] 不会实际删除任何文件")
        return len(objects)
    
    # 确认删除
    print(f"即将删除 {len(objects)} 个对象，是否继续？(yes/no): ", end="")
    response = input().strip().lower()
    if response not in ("yes", "y"):
        print("已取消")
        return 0
    
    print()
    print("开始删除...")
    deleted_count = delete_objects(endpoint, ak, sk, bucket, objects)
    
    print()
    print(f"删除完成！共删除 {deleted_count} 个对象")
    return deleted_count


def main():
    parser = argparse.ArgumentParser(
        description="删除 S3 指定前缀下的所有文件（使用 dataflow.utils.s3_plugin）",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
    # 删除指定前缀下的所有文件
    python delete_s3_prefix.py \\
        --endpoint http://s3.example.com \\
        --ak YOUR_ACCESS_KEY \\
        --sk YOUR_SECRET_KEY \\
        --prefix s3://pedia-doc-ai/wuziming/seal-clean-flow/v5/00000004/

    # 预览删除（不实际删除）
    python delete_s3_prefix.py \\
        --endpoint http://s3.example.com \\
        --ak YOUR_ACCESS_KEY \\
        --sk YOUR_SECRET_KEY \\
        --prefix s3://pedia-doc-ai/wuziming/seal-clean-flow/v5/00000004/ \\
        --dry-run
        """
    )
    
    parser.add_argument(
        "--endpoint",
        required=True,
        help="S3 端点地址（如 http://s3.example.com）"
    )
    parser.add_argument(
        "--ak",
        required=True,
        help="S3 访问密钥（Access Key）"
    )
    parser.add_argument(
        "--sk",
        required=True,
        help="S3 秘密密钥（Secret Key）"
    )
    parser.add_argument(
        "--prefix",
        required=True,
        help="S3 前缀（如 s3://bucket/path/to/prefix/）"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="预览模式，不实际删除文件"
    )
    
    args = parser.parse_args()
    
    try:
        deleted = delete_s3_prefix(
            endpoint=args.endpoint,
            ak=args.ak,
            sk=args.sk,
            prefix=args.prefix,
            dry_run=args.dry_run,
        )
        sys.exit(0 if deleted >= 0 else 1)
    except Exception as e:
        print(f"错误：{e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
