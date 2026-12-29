<script setup>
import { ref } from 'vue'
import { ElTable, ElTableColumn, ElTag } from '../../plugins/element'

const activeTab = ref('model') // 'model' | 'ctx' | 'matrix' | 'risk'

const sessionColumns = [
  { field: 'id', type: 'TEXT (PK)', desc: '会话 ID（UUID）' },
  { field: 'user_id', type: 'TEXT (IX)', desc: '数据隔离，纳入 BUSINESS_TABLES 统一回填' },
  { field: 'character_id', type: 'TEXT NOT NULL', desc: '关联 characters.id' },
  { field: 'work_id', type: 'TEXT NOT NULL', desc: '关联 works.id，用于取章节列表' },
  { field: 'anchor_chapter_id', type: 'TEXT 可空', desc: '认知锚点：NULL=跟随最新章节(A)，非空=指定章节(B)' },
  { field: 'unread_count', type: 'INTEGER DEFAULT 0', desc: '未读角标数' },
  { field: 'last_message', type: 'TEXT', desc: '微信式会话列表摘要' },
  { field: 'created_at / updated_at', type: 'REAL', desc: '时间戳' }
]

const messageColumns = [
  { field: 'id', type: 'INTEGER (PK)', desc: '自增消息 ID' },
  { field: 'session_id', type: 'TEXT NOT NULL (FK)', desc: '关联 role_chat_sessions(id) ON DELETE CASCADE' },
  { field: 'user_id', type: 'TEXT (IX)', desc: '数据隔离' },
  { field: 'sender', type: 'TEXT NOT NULL', desc: 'user / role / sys' },
  { field: 'content', type: 'TEXT NOT NULL', desc: '消息正文' },
  { field: 'tag', type: 'TEXT', desc: 'static(引导) / sys(分隔) / role(事实层) / fallback(演绎)' },
  { field: 'created_at', type: 'REAL', desc: '时间戳' }
]

const checkMatrix = [
  { item: '三条边界 B-1 / B-2 / B-3', impl: '提示词第【二】节全文 + 锚点前章节硬截断', status: '已实现' },
  { item: '解读层（当时的想法）', impl: '提示词第【四】节', status: '已实现' },
  { item: '事实层 / 解读层分离', impl: '第【三】/【四】节 + extract_role_fact_layer()', status: '已实现' },
  { item: '禁止注入 genre/summary/outline/其他角色', impl: '独立 role_context.py，零引用创作态上下文', status: '已实现' },
  { item: 'System Prompt 每轮完整保留', impl: 'build_role_llm_messages() 第 0 条强制置顶', status: '已实现' },
  { item: '认知锚点 A 起步 → B 演进', impl: 'A（默认最新）与 B（指定章节）均已实现', status: '已实现' },
  { item: '静态开场白、不消耗 LLM', impl: 'static 气泡「……有事？」', status: '已实现' },
  { item: '变量缺失降级', impl: 'tag=fallback / is_sparse / 提示词降级', status: '已实现' },
  { item: '会话与创作态物理隔离（AS-03）', impl: '独立双表 + 全局搜索不触及', status: '已实现' },
  { item: '角色卡头像（上传/外链/生成）', impl: 'characters.avatar + CharacterPanel', status: '已实现' }
]

const gapItems = [
  { code: 'G-01', title: '运营监控「会话下钻」归因角色对话', detail: 'stores/monitor.py get_session_breakdown 已通过 LEFT JOIN role_chat_sessions + characters 归因显示', state: '已修复', type: 'success' },
  { code: 'G-02', title: '角色卡删除后孤儿会话级联清理', detail: 'stores/characters.py delete_character 已级联删除 role_chat_sessions 与 role_chat_messages', state: '已修复', type: 'success' },
  { code: 'G-03', title: '别名/代称漏召回（如丞相/曹公/他）', detail: '当前采用角色本名字符串匹配，后续可引入角色别名表或 LLM 预抽取', state: '已知局限', type: 'warning' },
  { code: 'G-04', title: '提及 ≠ 亲身在场', detail: '段落中出现角色名但视角属于他人时，可能混入旁白信息', state: '已知局限', type: 'warning' },
  { code: 'G-06', title: '切换锚点清空旧历史消息', detail: '保证 B-1 时间边界不串台，切换锚点后重建事实层并清空旧对话', state: '已定策略', type: 'info' }
]
</script>

<template>
  <section class="admin-page arch-view">
    <div class="ap-head">
      <span class="aph-icon">🧩</span>
      <div>
        <h1>角色态架构 · 数据模型与上下文构造</h1>
        <p>第 2 期 · 现状固化 → 边界核对 → 差距修复与风险清单</p>
      </div>
      <div class="aph-right">
        <el-tag type="success" effect="dark" size="small">✅ 核对通过 · G-01/G-02 已修复</el-tag>
      </div>
    </div>

    <div class="ra-tabs">
      <button :class="{ active: activeTab === 'model' }" @click="activeTab = 'model'">🗄️ 数据模型</button>
      <button :class="{ active: activeTab === 'ctx' }" @click="activeTab = 'ctx'">🧠 上下文构造</button>
      <button :class="{ active: activeTab === 'matrix' }" @click="activeTab = 'matrix'">✅ 逐条核对</button>
      <button :class="{ active: activeTab === 'risk' }" @click="activeTab = 'risk'">⚠️ 差距与风险</button>
    </div>

    <!-- Tab 1: 数据模型 -->
    <div v-if="activeTab === 'model'" class="ra-pane">
      <div class="ra-qa-grid">
        <div class="ra-qa-card">
          <div class="raqa-q">① 存哪 · 独立双表隔离</div>
          <div class="raqa-a">新建 <b>role_chat_sessions</b> / <b>role_chat_messages</b>，与创作态 sessions/messages 物理隔离，满足 AS-03。</div>
        </div>
        <div class="ra-qa-card">
          <div class="raqa-q">② 喂什么 · 事实层切片</div>
          <div class="raqa-a"><b>resolve_anchor_and_chapters()</b> + <b>extract_role_fact_layer()</b>，按认知锚点截断并匹配角色段落。</div>
        </div>
        <div class="ra-qa-card">
          <div class="raqa-q">③ 怎么隔离 · 角色态构造器</div>
          <div class="raqa-a">独立 <b>core/role_context.py</b>，与创作态 build_model_context() 完全隔离，严禁注入全知信息。</div>
        </div>
      </div>

      <div class="ra-2col">
        <div class="panel">
          <div class="panel-hd"><h3>role_chat_sessions</h3><span class="ph-sub">会话元数据 · 微信式一对一</span></div>
          <el-table :data="sessionColumns" size="small" style="width: 100%">
            <el-table-column prop="field" label="字段" width="150" />
            <el-table-column prop="type" label="类型" width="130" />
            <el-table-column prop="desc" label="含义" />
          </el-table>
        </div>

        <div class="panel">
          <div class="panel-hd"><h3>role_chat_messages</h3><span class="ph-sub">角色对话消息流</span></div>
          <el-table :data="messageColumns" size="small" style="width: 100%">
            <el-table-column prop="field" label="字段" width="130" />
            <el-table-column prop="type" label="类型" width="140" />
            <el-table-column prop="desc" label="含义" />
          </el-table>
        </div>
      </div>
    </div>

    <!-- Tab 2: 上下文构造 -->
    <div v-if="activeTab === 'ctx'" class="ra-pane">
      <div class="ra-2col">
        <div class="panel">
          <div class="panel-hd"><h3>✅ 会注入角色态上下文</h3></div>
          <ul class="ra-list ok">
            <li>本角色卡 8 项人格定义（缺失字段按 §7.1 降级或省略）</li>
            <li>认知锚点及之前章节中与本角色相关的事实层切片（max_chars=2400）</li>
            <li>三条不可让渡边界（B-1 时间 / B-2 信息 / B-3 元认知）</li>
            <li>第 0 条 System Prompt 每轮强制置顶，不被滑动窗口截断</li>
          </ul>
        </div>
        <div class="panel">
          <div class="panel-hd"><h3>❌ 明确禁止注入（防全知破功）</h3></div>
          <ul class="ra-list no">
            <li>创作教练人设（bot_persona / 昵称）</li>
            <li>作品体裁 works.genre / 简介 summary / 大纲 outline</li>
            <li>其他角色卡（防止角色知道他人内心设定）</li>
            <li>前情承接 / 续写指引 / 用户上传的提示词文件</li>
          </ul>
        </div>
      </div>
    </div>

    <!-- Tab 3: 逐条核对 -->
    <div v-if="activeTab === 'matrix'" class="ra-pane">
      <div class="panel">
        <div class="panel-hd"><h3>第 1 期设计 ↔ 代码实现逐条核对</h3></div>
        <el-table :data="checkMatrix" size="small" style="width: 100%">
          <el-table-column prop="item" label="设计条目" min-width="200" />
          <el-table-column prop="impl" label="代码落点" min-width="260" />
          <el-table-column label="状态" width="100">
            <template #default="{ row }">
              <el-tag type="success" size="small" effect="dark">{{ row.status }}</el-tag>
            </template>
          </el-table-column>
        </el-table>
      </div>
    </div>

    <!-- Tab 4: 差距与风险 -->
    <div v-if="activeTab === 'risk'" class="ra-pane">
      <div class="panel">
        <div class="panel-hd"><h3>集成差距修复与已知局限</h3></div>
        <el-table :data="gapItems" size="small" style="width: 100%">
          <el-table-column prop="code" label="编号" width="80" />
          <el-table-column prop="title" label="事项" min-width="200" />
          <el-table-column prop="detail" label="说明与落点" min-width="300" />
          <el-table-column label="状态" width="100">
            <template #default="{ row }">
              <el-tag :type="row.type" size="small" effect="dark">{{ row.state }}</el-tag>
            </template>
          </el-table-column>
        </el-table>
      </div>
    </div>
  </section>
</template>

<style scoped>
.arch-view {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.ap-head {
  display: flex;
  align-items: center;
  gap: 14px;
  padding: 16px 20px;
  background: var(--bg-secondary);
  border: 1px solid var(--border-color);
  border-radius: 12px;
}

.aph-icon {
  font-size: 28px;
}

.ap-head h1 {
  font-size: 17px;
  font-weight: 700;
  color: var(--text-primary);
  margin: 0 0 4px;
}

.ap-head p {
  font-size: 11.5px;
  color: var(--text-muted);
  margin: 0;
}

.aph-right {
  margin-left: auto;
}

.ra-tabs {
  display: inline-flex;
  align-self: flex-start;
  gap: 4px;
  padding: 4px;
  background: var(--bg-secondary);
  border: 1px solid var(--border-color);
  border-radius: 10px;
}

.ra-tabs button {
  padding: 6px 14px;
  border-radius: 7px;
  font-size: 12.5px;
  font-weight: 600;
  color: var(--text-secondary);
  background: transparent;
  border: none;
  cursor: pointer;
}

.ra-tabs button.active {
  background: var(--accent-gradient);
  color: #fff;
}

.ra-qa-grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 12px;
  margin-bottom: 14px;
}

@media (max-width: 960px) {
  .ra-qa-grid,
  .ra-2col {
    grid-template-columns: 1fr !important;
  }
}

.ra-qa-card,
.panel {
  background: var(--bg-secondary);
  border: 1px solid var(--border-color);
  border-radius: 12px;
  padding: 15px 16px;
}

.raqa-q {
  font-size: 13px;
  font-weight: 700;
  color: var(--text-primary);
  margin-bottom: 6px;
}

.raqa-a {
  font-size: 12px;
  color: var(--text-secondary);
  line-height: 1.6;
}

.ra-2col {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 14px;
}

.panel-hd {
  display: flex;
  align-items: baseline;
  gap: 8px;
  margin-bottom: 12px;
}

.panel-hd h3 {
  font-size: 14px;
  font-weight: 700;
  color: var(--text-primary);
  margin: 0;
}

.ph-sub {
  font-size: 11px;
  color: var(--text-muted);
}

.ra-list {
  margin: 0;
  padding-left: 18px;
  font-size: 12.5px;
  line-height: 1.9;
  color: var(--text-secondary);
}

.ra-list.ok li::marker {
  color: #10b981;
}

.ra-list.no li::marker {
  color: #ef4444;
}
</style>

