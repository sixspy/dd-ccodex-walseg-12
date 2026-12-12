window.WalsegJournalRail = {
  name: "WalsegJournalRail",
  props: { entries: Array },
  template: `
  <section class="panel">
    <h2>回放日志册</h2>
    <p class="muted">检查点、投喂与段切换动作按 LSN 序落账。</p>
    <table v-if="entries.length">
      <thead><tr><th>时间</th><th>卷</th><th>段</th><th>LSN</th><th>动作</th><th>摘要</th></tr></thead>
      <tbody>
        <tr v-for="e in entries" :key="e.id">
          <td>{{ e.created_at }}</td><td>{{ e.volume_id }}</td><td>{{ e.seg_no }}</td>
          <td>{{ e.lsn }}</td><td>{{ e.action }}</td><td>{{ e.detail }}</td>
        </tr>
      </tbody>
    </table>
    <p v-else class="muted">暂无日志。</p>
    <p class="muted">seed_segment 行来自 fixtures 冷启动；ingest 行摘要含 accepted/total 页比。</p>
    <p class="muted">回放前须核对 LSN 单调性，检查点页 epoch 与数据页保持一致。</p>
    <p class="muted">slot_conflict 行表示同页槽双工抢写中后到帧被硬拒，正式段卷零增。</p>
  </section>`
};
