import re
import sys
import ipaddress
import statistics
from datetime import datetime
from collections import defaultdict

# ================= 1. 可调参数区（生产环境可按需放宽） =================

# 显式定义企业内网网段（RFC 1918），避免把文档/测试公网 IP 误判为内网
INTERNAL_NETWORKS = [
    ipaddress.ip_network("10.0.0.0/8"),
    ipaddress.ip_network("172.16.0.0/12"),
    ipaddress.ip_network("192.168.0.0/16"),
]

# 【规则1：横向扫描检测阈值】
HIGH_RISK_PORTS = {445, 135, 139, 3389, 22, 23, 1433, 3306}  # 常见横向传播/爆破端口
SCAN_WINDOW_SEC = 60         # 统计时间窗口（秒）
SCAN_DST_THRESHOLD = 4       # 去重目标 IP 阈值（测试用设 4，生产环境建议 10~20）
SCAN_MAX_AVG_BYTES = 100     # 平均字节上限（扫描探针包通常很小，过滤正常业务传输）

# 【规则2：C&C 远控心跳检测阈值】
IGNORE_BEACON_PORTS = {53, 123}  # 排除天然存在周期发包的 DNS/NTP 端口
COMMON_WEB_PORTS = {80, 443}     # 常见业务端口（用于区分告警等级）
BEACON_MIN_COUNT = 3             # 最少外联次数（测试用设 3，生产环境建议 5~10）
BEACON_MIN_INTERVAL = 1.0        # 最小平均间隔（秒），过滤 1 秒内正常并发下载
BEACON_MAX_JITTER = 1.5          # 间隔标准差上限（越小越像木马定时心跳）

# 匹配华为 USG 风格会话日志的正则表达式
LOG_PATTERN = re.compile(
    r"^(?P<time>[A-Z][a-z]{2}\s+\d+\s+\d{2}:\d{2}:\d{2}).*?"
    r"SrcIP=(?P<src_ip>[\d.]+)\s+SrcPort=(?P<src_port>\d+)\s+"
    r"DstIP=(?P<dst_ip>[\d.]+)\s+DstPort=(?P<dst_port>\d+)\s+"
    r"Proto=(?P<proto>\w+)\s+Action=(?P<action>\w+)\s+Bytes=(?P<bytes>\d+)"
)


def is_internal_ip(ip_str: str) -> bool:
    """判断 IP 是否属于企业内网"""
    try:
        ip_obj = ipaddress.ip_address(ip_str)
        return any(ip_obj in net for net in INTERNAL_NETWORKS)
    except ValueError:
        return False


def parse_logs(file_path: str) -> list:
    """逐行解析防火墙日志，提取结构化字段"""
    records = []
    current_year = datetime.now().year
    with open(file_path, "r", encoding="utf-8") as f:
        for line in f:
            match = LOG_PATTERN.search(line.strip())
            if not match:
                continue
            data = match.groupdict()
            # 补全年份后再转时间戳，兼容高版本 Python
            ts = datetime.strptime(f"{current_year} {data['time']}", "%Y %b %d %H:%M:%S")
            records.append({
                "ts": ts.timestamp(),
                "time_str": data["time"],
                "src_ip": data["src_ip"],
                "dst_ip": data["dst_ip"],
                "dst_port": int(data["dst_port"]),
                "proto": data["proto"],
                "action": data["action"],
                "bytes": int(data["bytes"]),
            })
    return records


def detect_lateral_scan(records: list) -> list:
    """检测内网横向扫描：同源 IP + 高危端口 + 窗口内扫多台不同内网 IP + 小包"""
    grouped = defaultdict(list)
    for r in records:
        if (
            is_internal_ip(r["src_ip"])
            and is_internal_ip(r["dst_ip"])
            and r["dst_port"] in HIGH_RISK_PORTS
        ):
            grouped[(r["src_ip"], r["dst_port"])].append(r)

    alerts = []
    for (src_ip, port), events in grouped.items():
        events.sort(key=lambda x: x["ts"])
        best_window = None

        # 滑动时间窗口：找出扫描目标最密集的 60 秒片段
        for i in range(len(events)):
            window_events = []
            for j in range(i, len(events)):
                if events[j]["ts"] - events[i]["ts"] <= SCAN_WINDOW_SEC:
                    window_events.append(events[j])
                else:
                    break
            unique_dsts = sorted({e["dst_ip"] for e in window_events})
            if best_window is None or len(unique_dsts) > len(best_window["unique_dsts"]):
                avg_bytes = sum(e["bytes"] for e in window_events) / len(window_events)
                best_window = {
                    "unique_dsts": unique_dsts,
                    "avg_bytes": avg_bytes,
                    "start_time": window_events[0]["time_str"],
                    "end_time": window_events[-1]["time_str"],
                }

        if (
            best_window
            and len(best_window["unique_dsts"]) >= SCAN_DST_THRESHOLD
            and best_window["avg_bytes"] <= SCAN_MAX_AVG_BYTES
        ):
            alerts.append({
                "src_ip": src_ip,
                "port": port,
                "unique_dst_count": len(best_window["unique_dsts"]),
                "sample_dsts": best_window["unique_dsts"][:5],
                "avg_bytes": round(best_window["avg_bytes"], 1),
                "time_range": f"{best_window['start_time']} ~ {best_window['end_time']}",
            })
    return alerts


def detect_cc_beacon(records: list) -> list:
    """检测 C&C 心跳：内网连固定外网 + 相邻请求时间间隔高度均匀"""
    grouped = defaultdict(list)
    for r in records:
        if (
            is_internal_ip(r["src_ip"])
            and not is_internal_ip(r["dst_ip"])
            and r["dst_port"] not in IGNORE_BEACON_PORTS
        ):
            grouped[(r["src_ip"], r["dst_ip"], r["dst_port"])].append(r)

    alerts = []
    for (src_ip, dst_ip, port), events in grouped.items():
        if len(events) < BEACON_MIN_COUNT:
            continue
        events.sort(key=lambda x: x["ts"])

        # 计算相邻两次连接的时间间隔，用标准差衡量“规律程度”
        intervals = [events[i + 1]["ts"] - events[i]["ts"] for i in range(len(events) - 1)]
        if len(intervals) < 2:
            continue

        avg_interval = statistics.mean(intervals)
        jitter = statistics.stdev(intervals)  # 标准差越接近 0，越像定时木马心跳
        avg_bytes = statistics.mean(e["bytes"] for e in events)

        if avg_interval >= BEACON_MIN_INTERVAL and jitter <= BEACON_MAX_JITTER:
            risk = "高危·非常规端口" if port not in COMMON_WEB_PORTS else "中危·常规端口周期外联"
            alerts.append({
                "risk": risk,
                "src_ip": src_ip,
                "dst": f"{dst_ip}:{port}",
                "hit_count": len(events),
                "avg_interval": round(avg_interval, 2),
                "jitter": round(jitter, 2),
                "avg_bytes": round(avg_bytes, 1),
                "time_range": f"{events[0]['time_str']} ~ {events[-1]['time_str']}",
            })
    return alerts


def main():
    log_file = sys.argv[1] if len(sys.argv) > 1 else "test_fw.log"
    try:
        records = parse_logs(log_file)
    except FileNotFoundError:
        print(f"找不到日志文件：{log_file}，请确认文件路径。")
        sys.exit(1)

    scan_alerts = detect_lateral_scan(records)
    cc_alerts = detect_cc_beacon(records)

    print(f"=== 防火墙日志安全分析报告（共解析有效会话 {len(records)} 条）===\n")

    print(f"[1] 内网横向扫描告警：{len(scan_alerts)} 条")
    for a in scan_alerts:
        print(
            f"  - 失陷嫌疑主机: {a['src_ip']} | 目标端口: {a['port']} | "
            f"去重目标数: {a['unique_dst_count']} 台 | 平均包长: {a['avg_bytes']} Bytes | "
            f"时间: {a['time_range']}"
        )
        print(f"    扫描目标样本: {', '.join(a['sample_dsts'])}")

    print(f"\n[2] C&C 远控心跳告警：{len(cc_alerts)} 条")
    for a in cc_alerts:
        print(
            f"  - [{a['risk']}] 嫌疑主机: {a['src_ip']} -> 外联: {a['dst']} | "
            f"命中: {a['hit_count']} 次 | 平均间隔: {a['avg_interval']}s (抖动±{a['jitter']}s) | "
            f"平均字节: {a['avg_bytes']} Bytes | 时间: {a['time_range']}"
        )

    print("\n=== 可直接复制喂给 AI 的浓缩摘要 ===")
    if not scan_alerts and not cc_alerts:
        print("未发现符合阈值的异常横向扫描或周期外联行为。")
    else:
        for a in scan_alerts:
            print(f"• {a['src_ip']} 在 {a['time_range']} 内对 {a['unique_dst_count']} 台内网主机发起 {a['port']} 端口小包扫描（均长 {a['avg_bytes']}B）。")
        for a in cc_alerts:
            print(f"• {a['src_ip']} 在 {a['time_range']} 内以平均 {a['avg_interval']} 秒（抖动 ±{a['jitter']}s）的固定周期外联 {a['dst']} 共 {a['hit_count']} 次。")


if __name__ == "__main__":
    main()