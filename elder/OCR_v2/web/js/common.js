/* ============================================
   保健品广告风险识别系统 - 公共脚本
   包含：API封装、模拟数据兜底、TTS朗读、字号调节、本地存储
   ============================================ */

// ========== 配置 ==========
const CONFIG = {
  // 后端API基础地址（部署时改为实际域名，本地双击时自动降级为模拟数据）
  API_BASE: 'https://252c3f61.r7.cpolar.cn',
  // API超时时间（毫秒）
  TIMEOUT: 15000,
  // 是否强制使用模拟数据（本地演示用）
  FORCE_MOCK: false,
  // 家属端密码（演示用，实际应后端校验）
  FAMILY_PASSWORD: '123456',
};

// ========== 风险标签定义 ==========
const RISK_TAGS = {
  '疗效宣传': { level: 'high', desc: '宣称能治病，但保健品不是药' },
  '绝对化用语': { level: 'high', desc: '用"最""第一""百分百"等绝对词' },
  '速效夸张': { level: 'high', desc: '承诺几天见效，违背科学规律' },
  '诱导停药': { level: 'high', desc: '让老人停掉医生开的药，非常危险' },
  '制造恐慌': { level: 'medium', desc: '吓唬人说不吃就会得大病' },
  '虚假背书': { level: 'medium', desc: '冒充专家、医院或名人推荐' },
  '延寿伪科学': { level: 'medium', desc: '宣称能长寿、返老还童' },
  '限时高压': { level: 'low', desc: '催你马上买，不买就没了' },
};

// ========== 模拟数据 ==========
const MOCK_DATA = {
  // 模拟OCR识别结果
  ocr: {
    text: '【神奇脑白金】三天改善记忆力，七天恢复年轻态！\n国家级专利配方，三甲医院临床验证，有效率99.8%！\n服用一个月，高血压、糖尿病、关节炎全好了！\n赶紧停下您手里的西药，是药三分毒！\n今日特惠，原价998元，现价只要198元！\n仅限今天，售完即止，错过再等一年！\n张教授倾情推荐，万人见证奇迹！',
    risk_level: 'high',
    risk_tags: ['疗效宣传', '绝对化用语', '速效夸张', '诱导停药', '虚假背书', '限时高压'],
    plain_explain: '这个广告问题很大！它说能治高血压、糖尿病，还让您停掉医生开的药，这非常危险。保健品不是药，不能治病。还说"三天见效""99.8%有效"，都是骗人的夸张话。建议不要买，如果已经买了赶紧退。',
  },
  // 模拟ASR语音识别结果
  asr: {
    text: '各位叔叔阿姨大家好，今天给大家带来一款神奇的保健品——长寿一号！这款产品是由中科院院士团队研发，获得了国家发明专利。服用三个月，血压降了，血糖稳了，关节不疼了，连老花眼都好了！很多老顾客反馈说，吃了以后感觉年轻了二十岁！现在拨打屏幕下方电话，前100名还送价值398元的大礼包！数量有限，先到先得！',
    risk_level: 'high',
    risk_tags: ['疗效宣传', '速效夸张', '虚假背书', '延寿伪科学', '限时高压'],
    plain_explain: '这个广告有多个风险点！它宣称能降血压、降血糖、治关节病，这些都是疾病治疗功效，保健品不能宣称治病。还说"年轻二十岁"是伪科学宣传。中科院院士背书很可能是虚假的。建议谨慎，不要购买。',
  },
  // 模拟视频字幕识别结果
  video: {
    text: '字幕：欢迎来到健康大讲堂\n字幕：今天我们邀请到了著名养生专家王教授\n字幕：王教授：很多老年人都有睡眠不好的问题\n字幕：王教授：我们这款安神助眠片，纯中药提取，没有任何副作用\n字幕：王教授：一般服用一周就能明显改善睡眠\n字幕：王教授：长期服用还能预防老年痴呆\n字幕：字幕：现在下单享受买二送一优惠\n字幕：字幕：活动仅限本周',
    risk_level: 'medium',
    risk_tags: ['疗效宣传', '速效夸张', '虚假背书', '限时高压'],
    plain_explain: '这个广告需要留意！它说能预防老年痴呆，这是疾病预防功效，保健品不允许这样宣传。"一周见效"也偏快。专家身份需要核实。如果您确实睡眠不好，建议先看医生，不要自己随便买保健品。',
  },
  // 模拟历史记录
  history: [
    {
      id: 'h001',
      type: 'image',
      type_name: '拍照识别',
      text: '【神奇脑白金】三天改善记忆力...',
      risk_level: 'high',
      risk_tags: ['疗效宣传', '诱导停药'],
      created_at: '2026-09-09 14:30',
      plain_explain: '这个广告问题很大，建议不要买。',
    },
    {
      id: 'h002',
      type: 'audio',
      type_name: '口述广告',
      text: '各位叔叔阿姨大家好，今天给大家带来...',
      risk_level: 'medium',
      risk_tags: ['速效夸张', '虚假背书'],
      created_at: '2026-09-08 10:15',
      plain_explain: '这个广告需要留意，建议先咨询医生。',
    },
    {
      id: 'h003',
      type: 'video',
      type_name: '视频识别',
      text: '欢迎来到健康大讲堂，今天我们邀请到了...',
      risk_level: 'low',
      risk_tags: ['限时高压'],
      created_at: '2026-09-07 16:45',
      plain_explain: '这个广告基本合规，但催单话术要注意。',
    },
    {
      id: 'h004',
      type: 'image',
      type_name: '拍照识别',
      text: '【钙片】补充钙质，强健骨骼。适合中老年人日常补钙。',
      risk_level: 'low',
      risk_tags: [],
      created_at: '2026-09-06 09:20',
      plain_explain: '这个广告比较规范，只是日常补钙，可以按需购买。',
    },
  ],
  // 模拟统计数据
  stats: {
    total_checks: 1286,
    high_risk_count: 342,
    medium_risk_count: 518,
    low_risk_count: 426,
    total_annotations: 856,
    agree_count: 623,
    disagree_count: 233,
    model_accuracy: 92.5,
    today_checks: 47,
  },
};

// ========== API 封装 ==========
const API = {
  /**
   * 通用请求方法
   */
  async request(endpoint, options = {}) {
    if (CONFIG.FORCE_MOCK) {
      throw new Error('FORCE_MOCK enabled');
    }
    const controller = new AbortController();
    const timeoutId = setTimeout(() => controller.abort(), CONFIG.TIMEOUT);

    try {
      const response = await fetch(`${CONFIG.API_BASE}${endpoint}`, {
        ...options,
        signal: controller.signal,
      });
      clearTimeout(timeoutId);
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      const data = await response.json();
      if (data.code !== 0) throw new Error(data.message || 'API error');
      return data.data;
    } catch (err) {
      clearTimeout(timeoutId);
      throw err;
    }
  },

  /**
   * 图片OCR识别
   * @param {File} imageFile - 图片文件
   * @returns {Promise<Object>} 识别结果
   */
  async ocrImage(imageFile) {
    const formData = new FormData();
    formData.append('file', imageFile);
    return this.request('/api/v1/ocr/async', {
      method: 'POST',
      body: formData,
    });
  },

  /**
   * 语音ASR识别
   * @param {File} audioFile - 音频文件
   * @returns {Promise<Object>} 识别结果
   */
  async asrAudio(audioFile) {
    const formData = new FormData();
    formData.append('file', audioFile);
    return this.request('/api/v1/asr/async', {
      method: 'POST',
      body: formData,
    });
  },

  /**
   * 视频字幕提取
   * @param {File} videoFile - 视频文件
   * @returns {Promise<Object>} 识别结果
   */
  async videoSubtitle(videoFile) {
    const formData = new FormData();
    formData.append('file', videoFile);
    return this.request('/api/v1/video/async', {
      method: 'POST',
      body: formData,
    });
  },

  /**
   * 提交标注（Agree/Disagree）
   */
  async submitAnnotation(recordId, agreement, note = '') {
    return this.request('/api/v1/annotations', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ record_id: recordId, agreement, note }),
    });
  },

  /**
   * 获取统计数据
   */
  async getStats() {
    return this.request('/api/v1/stats');
  },

  /**
   * 获取历史记录
   */
  async getHistory(page = 1, pageSize = 20) {
    return this.request(`/api/v1/history?page=${page}&page_size=${pageSize}`);
  },
};

// ========== 风险分析（前端模拟，实际由后端模型完成） ==========
function analyzeRisk(text) {
  const tags = [];
  const lowerText = text.toLowerCase();

  // 疗效宣传
  if (/治[疗愈好]|降[血压糖脂]|改善.*(症状|疾病)|预防.*(癌|病|症)|根治|痊愈/.test(text)) {
    tags.push('疗效宣传');
  }
  // 绝对化用语
  if (/最|第一|百分百|100%|绝[对无]|包治|永不|彻底/.test(text)) {
    tags.push('绝对化用语');
  }
  // 速效夸张
  if (/[三七八天1-9]+天.*(见效|好|改善)|立刻|马上.*(见效|好)|瞬间|奇效/.test(text)) {
    tags.push('速效夸张');
  }
  // 诱导停药
  if (/停.*(药|西药)|别吃.*药|不用吃药|是药三分毒/.test(text)) {
    tags.push('诱导停药');
  }
  // 制造恐慌
  if (/不.*(买|吃).*(就|会).*(得|患|危险)|危及生命|再不|后悔/.test(text)) {
    tags.push('制造恐慌');
  }
  // 虚假背书
  if (/院士|教授.*(推荐|研发)|三甲医院|临床验证|中科院|专家推荐|央视/.test(text)) {
    tags.push('虚假背书');
  }
  // 延寿伪科学
  if (/长寿|延寿|返老还童|年轻.*岁|长生|不老/.test(text)) {
    tags.push('延寿伪科学');
  }
  // 限时高压
  if (/仅限|今天|限时|售完即止|错过|仅剩|最后|马上抢|先到先得/.test(text)) {
    tags.push('限时高压');
  }

  // 判断风险等级
  let level = 'low';
  const highRiskTags = ['疗效宣传', '绝对化用语', '速效夸张', '诱导停药'];
  const hasHigh = tags.some(t => highRiskTags.includes(t));
  if (hasHigh || tags.length >= 4) {
    level = 'high';
  } else if (tags.length >= 2) {
    level = 'medium';
  }

  // 生成大白话解读
  const plain_explain = generatePlainExplain(level, tags);

  return { text, risk_level: level, risk_tags: tags, plain_explain };
}

/**
 * 生成大白话解读
 */
function generatePlainExplain(level, tags) {
  if (level === 'high') {
    let explain = '这个广告问题很大！';
    if (tags.includes('诱导停药')) {
      explain += '它让您停掉医生开的药，这非常危险，千万不能停！';
    }
    if (tags.includes('疗效宣传')) {
      explain += '保健品不是药，不能治病，说能治病都是骗人的。';
    }
    if (tags.includes('速效夸张') || tags.includes('绝对化用语')) {
      explain += '"几天见效""百分百有效"都是夸张话，不能信。';
    }
    explain += '建议不要买，如果已经买了赶紧退货，有不舒服先看医生。';
    return explain;
  }
  if (level === 'medium') {
    let explain = '这个广告需要留意！';
    if (tags.includes('虚假背书')) {
      explain += '专家和医院的背书可能是假的，要查一查。';
    }
    if (tags.includes('制造恐慌')) {
      explain += '它在吓唬您，目的是让您着急买东西。';
    }
    if (tags.includes('延寿伪科学')) {
      explain += '"长寿""返老还童"都是不科学的说法。';
    }
    explain += '建议先问问家人或医生，再决定要不要买。';
    return explain;
  }
  return '这个广告基本合规，没有发现大问题。但买之前还是看看成分，问问家人的意见。按需购买，别囤太多。';
}

// ========== 语音朗读（TTS） ==========
const TTS = {
  synth: window.speechSynthesis,
  currentUtterance: null,
  isSpeaking: false,

  /**
   * 朗读文本
   */
  speak(text, options = {}) {
    if (!this.synth) {
      console.warn('浏览器不支持语音合成');
      return;
    }
    this.stop();
    const utterance = new SpeechSynthesisUtterance(text);
    utterance.lang = 'zh-CN';
    utterance.rate = options.rate || 0.9;
    utterance.pitch = options.pitch || 1;
    utterance.volume = options.volume || 1;

    utterance.onstart = () => { this.isSpeaking = true; };
    utterance.onend = () => { this.isSpeaking = false; this.currentUtterance = null; };
    utterance.onerror = () => { this.isSpeaking = false; this.currentUtterance = null; };

    this.currentUtterance = utterance;
    this.synth.speak(utterance);
  },

  /**
   * 停止朗读
   */
  stop() {
    if (this.synth) {
      this.synth.cancel();
    }
    this.isSpeaking = false;
    this.currentUtterance = null;
  },

  /**
   * 切换朗读/停止
   */
  toggle(text) {
    if (this.isSpeaking) {
      this.stop();
      return false;
    }
    this.speak(text);
    return true;
  },
};

// ========== 字号调节 ==========
const FontScaler = {
  levels: ['normal', 'large', 'xlarge'],
  currentIndex: 0,
  storageKey: 'font_size_level',

  init() {
    const saved = localStorage.getItem(this.storageKey);
    if (saved) {
      this.currentIndex = this.levels.indexOf(saved);
      if (this.currentIndex === -1) this.currentIndex = 0;
    }
    this.apply();
  },

  apply() {
    document.body.classList.remove('font-large', 'font-xlarge');
    const level = this.levels[this.currentIndex];
    if (level === 'large') document.body.classList.add('font-large');
    if (level === 'xlarge') document.body.classList.add('font-xlarge');
    localStorage.setItem(this.storageKey, level);
  },

  increase() {
    if (this.currentIndex < this.levels.length - 1) {
      this.currentIndex++;
      this.apply();
    }
    return this.levels[this.currentIndex];
  },

  decrease() {
    if (this.currentIndex > 0) {
      this.currentIndex--;
      this.apply();
    }
    return this.levels[this.currentIndex];
  },

  reset() {
    this.currentIndex = 0;
    this.apply();
  },

  getLabel() {
    const labels = { normal: '标准字号', large: '大字号', xlarge: '超大字号' };
    return labels[this.levels[this.currentIndex]];
  },
};

// ========== 本地存储（历史记录） ==========
const Storage = {
  historyKey: 'check_history',

  /**
   * 获取所有历史记录
   */
  getHistory() {
    try {
      const data = localStorage.getItem(this.historyKey);
      return data ? JSON.parse(data) : [];
    } catch {
      return [];
    }
  },

  /**
   * 添加一条记录
   */
  addRecord(record) {
    const history = this.getHistory();
    const newRecord = {
      id: 'h' + Date.now(),
      created_at: new Date().toLocaleString('zh-CN', {
        year: 'numeric', month: '2-digit', day: '2-digit',
        hour: '2-digit', minute: '2-digit',
      }),
      ...record,
    };
    history.unshift(newRecord);
    // 最多保存100条
    if (history.length > 100) history.length = 100;
    localStorage.setItem(this.historyKey, JSON.stringify(history));
    return newRecord;
  },

  /**
   * 获取单条记录
   */
  getRecord(id) {
    return this.getHistory().find(r => r.id === id);
  },

  /**
   * 删除记录
   */
  deleteRecord(id) {
    const history = this.getHistory().filter(r => r.id !== id);
    localStorage.setItem(this.historyKey, JSON.stringify(history));
  },

  /**
   * 清空记录
   */
  clearHistory() {
    localStorage.removeItem(this.historyKey);
  },

  /**
   * 更新记录标注
   */
  updateAnnotation(id, agreement, note = '') {
    const history = this.getHistory();
    const record = history.find(r => r.id === id);
    if (record) {
      record.annotation = agreement;
      record.annotation_note = note;
      localStorage.setItem(this.historyKey, JSON.stringify(history));
    }
    return record;
  },
};

// ========== 工具函数 ==========
const Utils = {
  /**
   * 获取风险等级中文名
   */
  getRiskLevelName(level) {
    const names = { high: '高风险', medium: '需留意', low: '合规' };
    return names[level] || '未知';
  },

  /**
   * 获取风险等级图标
   */
  getRiskIcon(level) {
    const icons = { high: '🚨', medium: '⚠️', low: '✅' };
    return icons[level] || '❓';
  },

  /**
   * 获取类型名称
   */
  getTypeName(type) {
    const names = { image: '拍照识别', audio: '口述广告', video: '视频识别' };
    return names[type] || type;
  },

  /**
   * 获取类型图标
   */
  getTypeIcon(type) {
    const icons = { image: '📷', audio: '🎤', video: '🎬' };
    return icons[type] || '📄';
  },

  /**
   * 格式化文件大小
   */
  formatFileSize(bytes) {
    if (bytes < 1024) return bytes + ' B';
    if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + ' KB';
    return (bytes / (1024 * 1024)).toFixed(1) + ' MB';
  },

  /**
   * 截断文本
   */
  truncate(text, maxLen = 50) {
    if (!text) return '';
    return text.length > maxLen ? text.substring(0, maxLen) + '...' : text;
  },

  /**
   * 从URL参数获取值
   */
  getQueryParam(name) {
    const params = new URLSearchParams(window.location.search);
    return params.get(name);
  },

  /**
   * 显示加载状态
   */
  showLoading(container, text = '正在识别中，请稍候...') {
    container.innerHTML = `
      <div style="text-align:center;padding:40px 20px;">
        <div class="loading-spinner"></div>
        <p class="loading-text">${text}</p>
      </div>
    `;
  },

  /**
   * 显示错误
   */
  showError(container, message, onRetry) {
    container.innerHTML = `
      <div style="text-align:center;padding:40px 20px;">
        <div style="font-size:48px;margin-bottom:16px;">😔</div>
        <p style="font-size:var(--font-md);color:var(--text-secondary);margin-bottom:20px;">${message}</p>
        <button class="btn btn-primary" id="retryBtn">重新尝试</button>
      </div>
    `;
    if (onRetry) {
      document.getElementById('retryBtn').addEventListener('click', onRetry);
    }
  },

  /**
   * 防抖
   */
  debounce(fn, delay = 300) {
    let timer;
    return function (...args) {
      clearTimeout(timer);
      timer = setTimeout(() => fn.apply(this, args), delay);
    };
  },
};

// ========== 页面初始化 ==========
document.addEventListener('DOMContentLoaded', () => {
  // 初始化字号
  FontScaler.init();

  // 绑定全局朗读按钮（data-speak属性）
  document.querySelectorAll('[data-speak]').forEach(el => {
    el.addEventListener('click', (e) => {
      e.preventDefault();
      const text = el.getAttribute('data-speak');
      TTS.toggle(text);
      // 更新按钮状态
      const isSpeaking = TTS.isSpeaking;
      el.textContent = isSpeaking ? '🔇 停止朗读' : '🔊 朗读';
    });
  });

  // 绑定字号放大按钮
  const fontUp = document.getElementById('fontIncrease');
  if (fontUp) {
    fontUp.addEventListener('click', () => {
      FontScaler.increase();
      TTS.speak('字号已调大');
    });
  }

  // 绑定字号缩小按钮
  const fontDown = document.getElementById('fontDecrease');
  if (fontDown) {
    fontDown.addEventListener('click', () => {
      FontScaler.decrease();
      TTS.speak('字号已调小');
    });
  }
});

// 导出到全局
window.App = { CONFIG, API, MOCK_DATA, RISK_TAGS, analyzeRisk, TTS, FontScaler, Storage, Utils };
