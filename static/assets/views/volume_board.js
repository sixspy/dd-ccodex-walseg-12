window.WalsegVolumeBoard = {
  name: "WalsegVolumeBoard",
  props: { cards: Array },
  methods: {
    quotaLabel(card) {
      if (!window.WalsegFormat) return card.used_pages + "/" + card.quota_pages;
      return window.WalsegFormat.formatQuota(card.used_pages, card.quota_pages);
    },
    stateClass(card) {
      if (!card.slot_green) return "tag-bad";
      const ratio = card.quota_pages ? card.used_pages / card.quota_pages : 0;
      if (ratio >= 1) return "tag-bad";
      if (ratio >= 0.85) return "tag-warn";
      return "tag-ok";
    },
  },
  template: `
  <section class="panel">
    <h2>段卷配额看板</h2>
    <div class="fault-grid">
      <div v-for="c in cards" :key="c.vol_key" class="fault-card">
        <strong>{{ c.vol_key }}</strong>
        <div class="muted">分片 {{ c.shard_id }} · {{ c.status }}</div>
        <div :class="stateClass(c)">{{ quotaLabel(c) }}</div>
        <div class="muted">段 {{ c.segment_count }} · 隔离 {{ c.quarantine_rows }}</div>
        <div :class="c.slot_green ? 'tag-ok' : 'tag-bad'">
          页槽 {{ c.slot_green ? '账实一致' : '假绿' }}
        </div>
        <div class="muted">{{ c.note }}</div>
      </div>
    </div>
  </section>`,
};