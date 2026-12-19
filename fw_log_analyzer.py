import re
import sys
import argparse
import ipaddress
import statistics
from datetime import datetime
from collections import defaultdict

# ================= 1. 可调参数与安全护栏区 =================

INTERNAL_NETWORKS = [
    ipaddress.ip_network("10.0.0.0/8"),
    ipaddress.ip_network("172.16.0.0/12"),
    ipaddress.ip_network("192.168.0.0/16"),
]

# 核心资产白名单（网关/DNS/域控/跳板机等），绝不自动生成封堵命令
WHITELIST_IPS = {
    "10.10.20.1",
    "10.10.20.254",
    "114.114.114.114",
    "8.8.8.8",
}

# 规则1：横向扫描检测阈值
HIGH_RISK_PORTS = {445, 135, 139, 3389, 22, 23, 1433, 3306}
SCAN_WINDOW_SEC = 60
SCAN_DST_THRESHOLD = 4
SCAN_MAX_AVG_BYTES = 100

# 规则2：C&C 远控心跳检测阈值
IGNORE_BEACON_PORTS = {53, 123}
COMMON_WEB_PORTS = {80, 443}
BEACON_MIN_COUNT = 3
BEACON_MIN_INTERVAL = 1.0
BEACON_MAX_JITTER = 1.5

LOG_PATTERN = re.compile(
    r"^(?P<time>[A-Z][a-z]{2}\s+\d+\s+\d{2}:\d{2}:\d{2}).*?"
    r"SrcIP=(?P<src_ip>[\d.]+)\s+SrcPort=(?P<src_port>\d+)\s+"
    r"DstIP=(?P<dst_ip>[\d.]+)\s+DstPort=(?P<dst_port>\d+)\s+"
    r"Proto=(?P<proto>\w+)\s+Action=(?P<action>\w+)\s+Bytes=(?P<bytes>\d+)"
)


def is_internal_ip(ip_str: str) -> bool:
    try:
        ip_obj = ipaddress.ip_address(ip_str)
        return any(ip_obj in net for net in INTERNAL_NETWORKS)
    except ValueError:
        return False


def parse_logs(file_path: str) -> list:
    records = []
    current_year = datetime.now().year
    with open(file_path, "r", encoding="utf-8") as f:
        for line in f:
            match = LOG_PATTERN.search(line.strip())
            if not match:
                continue
            data = match.groupdict()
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

        intervals = [events[i + 1]["ts"] - events[i]["ts"] for i in range(len(events) - 1)]
        if len(intervals) < 2:
            continue

        avg_interval = statistics.mean(intervals)
        jitter = statistics.stdev(intervals)
        avg_bytes = statistics.mean(e["bytes"] for e in events)

        if avg_interval >= BEACON_MIN_INTERVAL and jitter <= BEACON_MAX_JITTER:
            risk = "高危·非常规端口" if port not in COMMON_WEB_PORTS else "中危·常规端口周期外联"
            alerts.append({
                "risk": risk,
                "src_ip": src_ip,
                "dst_ip": dst_ip,
                "dst_port": port,
                "dst": f"{dst_ip}:{port}",
                "hit_count": len(events),
                "avg_interval": round(avg_interval, 2),
                "jitter": round(jitter, 2),
                "avg_bytes": round(avg_bytes, 1),
                "time_range": f"{events[0]['time_str']} ~ {events[-1]['time_str']}",
            })
    return alerts


def generate_huawei_usg_playbook(scan_alerts: list, cc_alerts: list) -> str:
    infected_hosts = sorted({a["src_ip"] for a in scan_alerts} | {a["src_ip"] for a in cc_alerts})
    cc_servers = sorted({a["dst_ip"] for a in cc_alerts})

    lines = []
    lines.append("# =========================================================")
    lines.append("# 华为 USG 防火墙应急处置命令包（请人工核对 IP 后再粘贴执行）")
    lines.append("# 适用型号：USG6000 系列（VRP8 / eNSP USG6000V）")
    lines.append("# =========================================================")

    skipped_hosts = [ip for ip in infected_hosts if ip in WHITELIST_IPS]
    skipped_cc = [ip for ip in cc_servers if ip in WHITELIST_IPS]
    if skipped_hosts or skipped_cc:
        lines.append("\n# [警告] 以下 IP 命中核心资产白名单，已跳过封堵命令生成，请立即人工核实：")
        for ip in skipped_hosts + skipped_cc:
            lines.append(f"#   - 白名单保护 IP: {ip}")

    block_hosts = [ip for ip in infected_hosts if ip not in WHITELIST_IPS]
    block_cc = [ip for ip in cc_servers if ip not in WHITELIST_IPS]

    if not block_hosts and not block_cc:
        lines.append("\n# 无可生成的非白名单封堵目标。")
        return "\n".join(lines)

    rule_names = []

    lines.append("\n# --- [步骤 1] 配置顶置 Deny 安全策略（阻断新建连接） ---")
    lines.append("system-view")
    lines.append("security-policy")

    for ip in block_hosts:
        rname = f"Deny_Host_{ip.replace('.', '_')}"
        rule_names.append(rname)
        lines.append(f" rule name {rname}")
        lines.append("  description Emergency_Block_Infected_Host")
        lines.append(f"  source-address {ip} 32")
        lines.append("  action deny")
        lines.append(f" rule move {rname} top")

    for ip in block_cc:
        rname = f"Deny_CC_{ip.replace('.', '_')}"
        rule_names.append(rname)
        lines.append(f" rule name {rname}")
        lines.append("  description Emergency_Block_CC_Server")
        lines.append(f"  destination-address {ip} 32")
        lines.append("  action deny")
        lines.append(f" rule move {rname} top")

    lines.append("quit")
    lines.append("return")

    lines.append("\n# --- [步骤 2] 查留证并清理存量会话（切断已建立的 C&C 长连接） ---")
    lines.append("# 提示：请先执行 display 截图留证，再执行 reset 断连（不同版本可用 ? 核对参数）")
    for ip in block_hosts:
        lines.append(f"display firewall session table verbose source inside {ip}")
        lines.append(f"reset firewall session table source inside {ip}")
    for ip in block_cc:
        lines.append(f"display firewall session table verbose destination inside {ip}")
        lines.append(f"reset firewall session table destination inside {ip}")

    if block_hosts:
        lines.append("\n# --- [步骤 3] 园区交换机定位与断网隔离参考（切勿直接断电重启主机） ---")
        for ip in block_hosts:
            lines.append(f"# 核心查 ARP 获取 MAC: display arp | include {ip}")
            lines.append("# 逐级查 MAC 找接入端口: display mac-address <上步获取的MAC>")
            lines.append("# 接入端口物理隔离: interface <端口> -> shutdown (或划入隔离VLAN)")

    lines.append("\n# --- [步骤 4] 回滚命令（如确认误报或主机清理完毕后恢复放行） ---")
    lines.append("system-view")
    lines.append("security-policy")
    for rname in rule_names:
        lines.append(f" undo rule name {rname}")
    lines.append("quit")
    lines.append("return")

    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(
        description="防火墙会话日志安全分析与华为 USG 应急处置命令生成工具 (v1.1)"
    )
    parser.add_argument("log_file", nargs="?", default="test_fw.log", help="待分析的防火墙日志路径")
    parser.add_argument("--export", action="store_true", help="将生成的华为 USG 应急命令导出为 txt 文件")
    args = parser.parse_args()

    try:
        records = parse_logs(args.log_file)
    except FileNotFoundError:
        print(f"找不到日志文件：{args.log_file}，请确认文件路径。")
        sys.exit(1)

    scan_alerts = detect_lateral_scan(records)
    cc_alerts = detect_cc_beacon(records)

    print(f"=== 防火墙日志安全分析报告 v1.1（共解析有效会话 {len(records)} 条）===\n")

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
        return

    for a in scan_alerts:
        print(f"• {a['src_ip']} 在 {a['time_range']} 内对 {a['unique_dst_count']} 台内网主机发起 {a['port']} 端口小包扫描（均长 {a['avg_bytes']}B）。")
    for a in cc_alerts:
        print(f"• {a['src_ip']} 在 {a['time_range']} 内以平均 {a['avg_interval']} 秒（抖动 ±{a['jitter']}s）的固定周期外联 {a['dst']} 共 {a['hit_count']} 次。")

    playbook = generate_huawei_usg_playbook(scan_alerts, cc_alerts)
    print(f"\n{playbook}")

    if args.export:
        out_name = "usg_remediation.txt"
        with open(out_name, "w", encoding="utf-8") as f:
            f.write(playbook + "\n")
        print(f"\n[已导出] 华为 USG 应急处置命令已保存至：{out_name}")


if __name__ == "__main__":
    main()
