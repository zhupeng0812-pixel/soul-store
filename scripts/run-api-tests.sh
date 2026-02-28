#!/usr/bin/env bash
# 一键运行 SoulStore Core API 接口测试，结果输出到 output/ 目录
# 用法：在项目根目录执行 ./scripts/run-api-tests.sh 或 bash scripts/run-api-tests.sh
# 前置：PostgreSQL 已启动，已执行 alembic upgrade head 与 seeds.seed（或先执行 ./scripts/dev-start.sh 再 Ctrl+C 停掉服务后运行本脚本）

set -e

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
CORE_DIR="$REPO_ROOT/soulstore-core"
OUTPUT_DIR="$REPO_ROOT/output"
TIMESTAMP="$(date +%Y%m%d-%H%M%S)"

mkdir -p "$OUTPUT_DIR"

echo "==> 输出目录: $OUTPUT_DIR"
echo "==> 安装依赖并运行 API 测试..."
cd "$CORE_DIR"
uv sync --quiet

SOULSTORE_TEST=1 uv run pytest tests/ -v --tb=short \
  --junitxml="$OUTPUT_DIR/test-results.xml" \
  2>&1 | tee "$OUTPUT_DIR/test-report.txt"

EXIT_CODE=${PIPESTATUS[0]}

# 生成带时间戳的副本，便于保留历史
cp "$OUTPUT_DIR/test-report.txt" "$OUTPUT_DIR/test-report-$TIMESTAMP.txt"
cp "$OUTPUT_DIR/test-results.xml" "$OUTPUT_DIR/test-results-$TIMESTAMP.xml"

# 生成简要摘要
SUMMARY="$OUTPUT_DIR/test-summary.txt"
echo "SoulStore Core API 测试" > "$SUMMARY"
echo "运行时间: $(date '+%Y-%m-%d %H:%M:%S %Z')" >> "$SUMMARY"
echo "结果: $([ $EXIT_CODE -eq 0 ] && echo '全部通过' || echo '存在失败')" >> "$SUMMARY"
echo "退出码: $EXIT_CODE" >> "$SUMMARY"
tail -5 "$OUTPUT_DIR/test-report.txt" >> "$SUMMARY"
echo "" >> "$SUMMARY"
echo "详细报告: output/test-report.txt" >> "$SUMMARY"
echo "JUnit XML: output/test-results.xml" >> "$SUMMARY"

echo ""
echo "==> 测试结果已写入 $OUTPUT_DIR/"
echo "    test-report.txt   - 完整控制台输出"
echo "    test-results.xml  - JUnit XML"
echo "    test-summary.txt  - 简要摘要"
echo "    test-report-$TIMESTAMP.txt / test-results-$TIMESTAMP.xml - 带时间戳副本"
exit $EXIT_CODE
