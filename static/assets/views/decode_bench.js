window.WalsegDecodeBench = {
  name: "WalsegDecodeBench",
  props: { faults: Array },
  data() { return { pages: [], busy: false }; },
  methods: {
    async preview() {
      const file = this.$refs.sample.files[0];
      if (!file) return;
      const fd = new FormData(); fd.append("file", file);
      this.busy = true;
      try {
        const res = await fetch("/api/decode/preview", { method: "POST", body: fd, credentials: "include" });
        const data = await res.json();
        this.pages = data.pages || [];
      } finally { this.busy = false; }
    }
  },
  template: `
  <section class="panel">
    <h2>解码预览与页型故障表</h2>
    <div class="form-row">
      <label>样本页文件<input type="file" ref="sample"/></label>
      <button class="btn" :disabled="busy" @click="preview">扫页预览</button>
    </div>
    <div class="grid-two">
      <div>
        <h3 class="muted">扫页结果</h3>
        <div v-for="p in pages" :key="p.index" class="theme-line-2" style="margin-bottom:8px">
          <span :class="p.ok ? 'tag-ok' : 'tag-bad'">#{{ p.index }}</span>
          <span v-if="p.ok"> LSN {{ p.lsn }} · 记录 {{ p.records.length }}</span>
          <span v-else> {{ p.error_code }}</span>
        </div>
      </div>
      <div>
        <h3 class="muted">登记故障（未接线）</h3>
        <div class="fault-grid">
          <div v-for="f in faults" :key="f.slug" class="fault-card">
            <strong>{{ f.cut_id }}. {{ f.title }}</strong><br/>
            <span class="muted">页型 0x{{ f.page_type.toString(16) }} · {{ f.wired ? '已接' : '空桩' }}</span>
          </div>
        </div>
      </div>
    </div>
    <p class="muted">扫页预览不上账，仅供值班对照 TLV 偏移与错误码。</p>
    <p class="muted">页型故障表通过页型登记表发现，与 ribwave 文件名扫描机制不同。</p>
  </section>`
};
