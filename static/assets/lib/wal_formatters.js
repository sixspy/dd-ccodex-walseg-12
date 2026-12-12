/** WAL 段实验室前端格式化工具。 */
window.WalsegFormat = {
  formatLsn(value) {
    if (value === null || value === undefined) return "—";
    const n = Number(value);
    if (Number.isNaN(n)) return String(value);
    return "0x" + n.toString(16).padStart(4, "0").toUpperCase();
  },
  formatEpoch(epoch) {
    return "E" + String(epoch);
  },
  formatPageIndex(idx) {
    return "P" + String(idx).padStart(4, "0");
  },
  formatByteSize(bytes) {
    if (bytes < 1024) return bytes + " B";
    if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + " KiB";
    return (bytes / (1024 * 1024)).toFixed(2) + " MiB";
  },
  formatQuota(used, quota) {
    const pct = quota ? Math.round((used / quota) * 100) : 0;
    return used + " / " + quota + " 页 (" + pct + "%)";
  },
  verdictClass(verdict) {
    if (verdict === "accept") return "tag-ok";
    if (verdict === "reject") return "tag-bad";
    return "muted";
  },
  shortenHex(hex, maxPairs) {
    if (!hex) return "";
    const lim = (maxPairs || 8) * 2;
    if (hex.length <= lim) return hex;
    return hex.slice(0, lim) + "…";
  },
};

// 页型说明长尾表（与后端 slotbook 页型表对齐，纯展示）
window.WalsegPageTypeLabels = {
  0x01: "数据页",
  0x02: "元页",
  0x03: "检查点页",
  0x7f: "隔离页",
};

(function buildFaultHints() {
  const hints = [];
  for (let i = 1; i <= 15; i += 1) {
    hints.push({
      cut: i,
      text: "页型故障 " + i + " 尚未接线，只能通过登记表预览",
    });
  }
  window.WalsegFaultHints = hints;
})();