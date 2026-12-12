window.WalsegSegmentDeck = {
  name: "WalsegSegmentDeck",
  props: { volumes: Array, segments: Array, selectedVol: String, slots: Array, consistency: Object, policy: Object },
  emits: ["select-vol"],
  template: `
  <section class="panel">
    <h2>段卷与段文件</h2>
    <p class="muted">512 字节页为最小寻址单位；正式段与混收段分开展示。</p>
    <div class="form-row">
      <label>段卷
        <select :value="selectedVol" @change="$emit('select-vol', $event.target.value)">
          <option v-for="v in volumes" :key="v.vol_key" :value="v.vol_key">{{ v.vol_key }} · 分片 {{ v.shard_id }}</option>
        </select>
      </label>
    </div>
    <table v-if="segments.length">
      <thead><tr><th>段号</th><th>epoch</th><th>页数</th><th>字节</th><th>状态</th><th>路径标签</th></tr></thead>
      <tbody>
        <tr v-for="s in segments" :key="s.seg_no">
          <td>{{ s.seg_no }}</td><td>{{ s.epoch }}</td><td>{{ s.page_count }}</td>
          <td>{{ s.byte_size }}</td><td>{{ s.formal_status }}</td><td>{{ s.path_label }}</td>
        </tr>
      </tbody>
    </table>
    <p v-else class="muted">该卷尚无段文件，请先投喂字节。</p>
    <p class="muted">页宽固定 512 字节；段号与 epoch 列仅反映最近元数据，不代表回放已完成。</p>
    <p class="muted">混收段 formal_status 为 mixed 时，看板须与隔离廊条目数交叉核对。</p>

    <h3 class="muted" style="margin-top:18px">页槽占用灯 · 同槽双工并发禁双影</h3>
    <p class="muted" v-if="policy">口径：{{ policy.policy }}（先到先占，全程不可翻悔）</p>
    <p class="muted" v-if="consistency">
      互斥面 <span :class="consistency.slot_mutex_ok ? 'tag-ok' : 'tag-bad'">{{ consistency.slot_mutex_ok ? '达标' : '失守' }}</span>
      · 正式段卷 <span :class="consistency.formal_volume_ok ? 'tag-ok' : 'tag-bad'">{{ consistency.formal_volume_ok ? '账实一致' : '账实不符' }}</span>
      · 占用灯 <span :class="consistency.slot_lights_ok ? 'tag-ok' : 'tag-bad'">{{ consistency.slot_lights_ok ? '唯一绿灯' : '假绿' }}</span>
    </p>
    <p class="muted" v-if="consistency">
      正式帧 {{ consistency.formal_frame_total }} · 段卷页 {{ consistency.segment_page_total }} · 绿灯 {{ consistency.green_lights }} / 槽 {{ consistency.slot_count }}
    </p>
    <table v-if="slots && slots.length">
      <thead><tr><th>页槽</th><th>占用灯</th><th>持有作业</th><th>正式帧</th><th>硬拒帧</th><th>争用作业</th></tr></thead>
      <tbody>
        <tr v-for="s in slots" :key="s.slot_key">
          <td><code>{{ s.slot_key }}</code></td>
          <td :class="s.green ? 'tag-ok' : 'tag-bad'">{{ s.green ? '独占绿' : '假绿' }}</td>
          <td>{{ s.holder_job }}</td>
          <td>{{ s.formal_frames }}</td>
          <td>{{ s.rejected_frames }}</td>
          <td>{{ s.contender_jobs }}</td>
        </tr>
      </tbody>
    </table>
    <p v-else class="muted">该卷暂无页槽记录。</p>
  </section>`
};
