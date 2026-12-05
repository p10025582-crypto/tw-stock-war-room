<!DOCTYPE html>
<html lang="zh-TW">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>台股戰情室 · 盤前速報與雙週財經行事曆</title>
  <script src="https://cdn.tailwindcss.com"></script>
  <style>
    @import url('https://fonts.googleapis.com/css2?family=Noto+Sans+TC:wght@400;500;700;900&family=JetBrains+Mono:wght@500;700&display=swap');
    body {
      font-family: 'Noto Sans TC', sans-serif;
      background-color: #090d16;
      color: #f1f5f9;
      font-size: 16px;
    }
    .font-mono-num {
      font-family: 'JetBrains Mono', monospace;
      font-variant-numeric: tabular-nums;
    }
    .gold-gradient-text {
      background: linear-gradient(90deg, #fcd34d 0%, #f59e0b 100%);
      -webkit-background-clip: text;
      -webkit-text-fill-color: transparent;
    }
    .card-bg {
      background-color: #111827;
      border: 1px solid #1e293b;
    }
    .tab-active {
      background-color: #f59e0b;
      color: #090d16;
      font-weight: 800;
    }
    .tab-inactive {
      background-color: #1e293b;
      color: #cbd5e1;
    }
    .tab-inactive:hover {
      background-color: #334155;
      color: #ffffff;
    }
  </style>
</head>
<body class="min-h-screen pb-14">

  <!-- 頂部戰情總覽列 -->
  <header class="border-b border-slate-800 bg-[#0d1320] sticky top-0 z-30 shadow-xl">
    <div class="max-w-7xl mx-auto px-4 py-4">
      <div class="flex flex-col lg:flex-row lg:items-center lg:justify-between gap-3.5">
        
        <!-- 左側標題與更新狀態 -->
        <div class="flex items-start sm:items-center gap-3">
          <div class="w-12 h-12 rounded-xl bg-gradient-to-br from-amber-400 to-amber-600 flex items-center justify-center text-slate-950 font-black text-2xl shrink-0 shadow-md">
            戰
          </div>
          <div>
            <div class="flex items-center gap-2 flex-wrap">
              <span class="text-xs sm:text-sm font-bold tracking-wider uppercase text-amber-400">TAIWAN & US MARKET BRIEF</span>
              <span id="update-badge" class="text-xs sm:text-sm px-2.5 py-0.5 rounded bg-slate-800 text-slate-200 border border-slate-700 font-mono-num">
                資料載入中...
              </span>
            </div>
            <h1 class="text-2xl sm:text-3xl font-black tracking-tight text-white mt-1">
              台股戰情室 <span class="gold-gradient-text">盤前速報 & 行事曆</span>
            </h1>
          </div>
        </div>

        <!-- 右側今日一句話總結 -->
        <div class="bg-slate-900/95 border border-amber-500/50 rounded-xl px-4 py-3 lg:max-w-md">
          <div class="flex items-center justify-between gap-2 mb-1">
            <span class="text-xs sm:text-sm font-bold text-amber-400 tracking-wider">⚡ AI 盤勢一句話定調</span>
            <span class="text-xs text-slate-400">紅漲綠跌 · 台灣時間</span>
          </div>
          <p id="ai-one-liner" class="text-[17px] sm:text-lg font-bold text-white leading-snug">
            載入最新盤勢定調中...
          </p>
        </div>
      </div>

      <!-- 主分頁切換列（既有 3 頁 + 新增第 4 頁大盤估值與外資水位） -->
      <div class="flex items-center gap-2.5 mt-4 overflow-x-auto pb-1">
        <button onclick="switchTab('brief', this)" id="btn-brief" class="tab-active px-4 py-2.5 rounded-xl text-[15px] sm:text-base transition whitespace-nowrap">
          📊 每日盤前早報
        </button>
        <button onclick="switchTab('calendar', this)" id="btn-calendar" class="tab-inactive px-4 py-2.5 rounded-xl text-[15px] sm:text-base transition whitespace-nowrap">
          📅 雙週財經行事曆
        </button>
        <button onclick="switchTab('earnings', this)" id="btn-earnings" class="tab-inactive px-4 py-2.5 rounded-xl text-[15px] sm:text-base transition whitespace-nowrap">
          🔗 財報與台股供應鏈
        </button>
        <button onclick="switchTab('valuation', this)" id="btn-valuation" class="tab-inactive px-4 py-2.5 rounded-xl text-[15px] sm:text-base transition whitespace-nowrap">
          📈 大盤估值與外資水位
        </button>
      </div>
    </div>
  </header>

  <main class="max-w-7xl mx-auto px-4 pt-5">

    <!-- ==================== 分頁 1：每日盤前早報 ==================== -->
    <section id="tab-brief" class="space-y-6">

      <!-- 置頂：未來 48 小時即將發生提醒卡 -->
      <div class="bg-gradient-to-r from-amber-500/15 via-slate-900 to-slate-900 border border-amber-500/40 rounded-2xl p-4 sm:p-5">
        <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-2 mb-3.5">
          <div class="flex items-center gap-2">
            <span class="px-2.5 py-0.5 rounded bg-amber-500 text-slate-950 font-black text-xs sm:text-sm">即將發生</span>
            <h2 class="text-[17px] sm:text-lg font-bold text-amber-300">未來 48 小時重要事件倒數</h2>
          </div>
          <button onclick="switchTab('calendar', document.getElementById('btn-calendar'))" class="text-sm text-amber-400 hover:text-amber-300 underline text-left sm:text-right font-medium">
            查看完整雙週行事曆 →
          </button>
        </div>
        <div id="upcoming-events" class="grid grid-cols-1 md:grid-cols-3 gap-3.5"></div>
      </div>

      <!-- 美股四大指數 & 台指期夜盤 -->
      <div>
        <div class="flex items-center justify-between flex-wrap gap-2 mb-3">
          <div class="flex items-center gap-2">
            <span class="px-2.5 py-0.5 rounded bg-amber-500/20 text-amber-400 border border-amber-500/30 text-xs sm:text-sm font-bold">戰況</span>
            <h2 class="text-lg sm:text-xl font-black text-white">美股四大指數 & 台指期夜盤收盤</h2>
          </div>
          <span id="us-closed-badge" class="hidden px-3 py-1 rounded-full bg-amber-500/20 border border-amber-400/60 text-amber-300 text-xs sm:text-sm font-bold"></span>
        </div>
        <div id="us-indices" class="grid grid-cols-2 lg:grid-cols-5 gap-3.5"></div>
      </div>

      <!-- 中間雙欄 -->
      <div class="grid grid-cols-1 lg:grid-cols-12 gap-5">
        
        <!-- 左欄 (7欄) -->
        <div class="lg:col-span-7 space-y-5">
          
          <div class="card-bg rounded-2xl p-4 sm:p-5">
            <div class="flex items-center justify-between mb-3.5">
              <div class="flex items-center gap-2">
                <span class="px-2.5 py-0.5 rounded bg-blue-500/20 text-blue-400 border border-blue-500/30 text-xs sm:text-sm font-bold">主力</span>
                <h3 class="text-[17px] sm:text-lg font-bold text-white">美股科技七巨頭</h3>
              </div>
              <span class="text-xs sm:text-sm text-slate-400">隔夜漲跌幅</span>
            </div>
            <div id="us-mag7" class="grid grid-cols-2 sm:grid-cols-4 gap-3"></div>
          </div>

          <div class="card-bg rounded-2xl p-4 sm:p-5">
            <div class="flex items-center justify-between mb-3.5">
              <div class="flex items-center gap-2">
                <span class="px-2.5 py-0.5 rounded bg-purple-500/20 text-purple-400 border border-purple-500/30 text-xs sm:text-sm font-bold">焦點</span>
                <h3 class="text-[17px] sm:text-lg font-bold text-white">AI 晶片與半導體關鍵股</h3>
              </div>
              <span class="text-xs sm:text-sm text-slate-400">牽動電子權值</span>
            </div>
            <div id="us-semi" class="grid grid-cols-2 sm:grid-cols-5 gap-3"></div>
          </div>

          <div class="card-bg rounded-2xl p-4 sm:p-5">
            <div class="flex items-center justify-between mb-3.5">
              <div class="flex items-center gap-2">
                <span class="px-2.5 py-0.5 rounded bg-rose-500/20 text-rose-400 border border-rose-500/30 text-xs sm:text-sm font-bold">連動</span>
                <h3 class="text-[17px] sm:text-lg font-bold text-white">台灣 ADR 表現</h3>
              </div>
              <span class="text-xs sm:text-sm text-slate-400">開盤風向球</span>
            </div>
            <div id="us-adr" class="grid grid-cols-2 sm:grid-cols-4 gap-3"></div>
          </div>

        </div>

        <!-- 右欄 (5欄) -->
        <div class="lg:col-span-5 space-y-5">

          <div class="card-bg rounded-2xl p-4 sm:p-5">
            <div class="flex items-start sm:items-center justify-between flex-wrap gap-2 border-b border-slate-800 pb-3 mb-3.5">
              <div class="flex items-center gap-2">
                <span class="px-2.5 py-0.5 rounded bg-amber-500/20 text-amber-400 border border-amber-500/30 text-xs sm:text-sm font-bold">籌碼</span>
                <h3 class="text-[17px] sm:text-lg font-bold text-white">三大法人買賣超（上市＋上櫃）</h3>
              </div>
              <span id="chips-date" class="text-xs sm:text-sm text-slate-300 font-mono-num">單位：億元</span>
            </div>
            <div id="tw-status-banner" class="hidden mb-3 px-3 py-1.5 rounded-lg bg-slate-800/90 border border-slate-700 text-amber-300 text-xs sm:text-sm font-bold"></div>
            <div id="institutional-box" class="space-y-3"></div>
          </div>

          <div class="card-bg rounded-2xl p-4 sm:p-5">
            <div class="flex items-center justify-between flex-wrap gap-1.5 mb-3.5">
              <div class="flex items-center gap-2">
                <span class="px-2.5 py-0.5 rounded bg-emerald-500/20 text-emerald-400 border border-emerald-500/30 text-xs sm:text-sm font-bold">槓桿</span>
                <h3 class="text-[17px] sm:text-lg font-bold text-white">上市 / 上櫃融資餘額變化</h3>
              </div>
              <span id="margin-date" class="text-xs sm:text-sm text-amber-300 font-mono-num font-medium"></span>
            </div>
            <div id="margin-box" class="grid grid-cols-2 gap-3"></div>
          </div>

          <div class="card-bg rounded-2xl p-4 sm:p-5">
            <div class="flex items-center justify-between mb-3">
              <div class="flex items-center gap-2">
                <span class="px-2.5 py-0.5 rounded bg-cyan-500/20 text-cyan-400 border border-cyan-500/30 text-xs sm:text-sm font-bold">風向</span>
                <h3 class="text-[17px] sm:text-lg font-bold text-white">美債 · 原油 · VIX · 台幣匯率</h3>
              </div>
            </div>
            <div id="macro-box" class="divide-y divide-slate-800/80"></div>
          </div>

        </div>
      </div>

      <!-- 底部：AI 觀點與看盤邏輯 -->
      <div class="card-bg rounded-2xl p-4 sm:p-5">
        <div class="flex items-center gap-2 mb-3.5">
          <span class="px-2.5 py-0.5 rounded bg-amber-500 text-slate-950 text-xs sm:text-sm font-black">觀點</span>
          <h3 class="text-lg sm:text-xl font-black text-white">今日看盤邏輯與觀察重點</h3>
        </div>
        <div id="ai-points" class="grid grid-cols-1 md:grid-cols-3 gap-4"></div>
      </div>

    </section>

    <!-- ==================== 分頁 2：雙週財經行事曆 ==================== -->
    <section id="tab-calendar" class="hidden space-y-5">
      <div class="card-bg rounded-2xl p-4 sm:p-5 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h2 class="text-lg sm:text-xl font-black text-white">雙週財經重要行事曆（當週 W1 ＋ 下週 W2）</h2>
          <p class="text-sm text-slate-300 mt-1">所有時間皆已自動換算為「台灣時間 (24小時制)」，依時間先後由上往下排列。</p>
        </div>
        <div class="flex items-center gap-2 flex-wrap">
          <button onclick="filterCalendar('all', this)" class="cal-filter px-3.5 py-2 rounded-xl text-sm font-bold bg-amber-500 text-slate-950">全部顯示</button>
          <button onclick="filterCalendar('hot', this)" class="cal-filter px-3.5 py-2 rounded-xl text-sm font-bold bg-slate-800 text-slate-200 hover:bg-slate-700">🔥 只看決戰日</button>
          <button onclick="filterCalendar('EARNINGS', this)" class="cal-filter px-3.5 py-2 rounded-xl text-sm font-bold bg-slate-800 text-slate-200 hover:bg-slate-700">📊 美台財報/營收</button>
        </div>
      </div>

      <div id="calendar-grid" class="grid grid-cols-1 lg:grid-cols-2 gap-5"></div>
    </section>

    <!-- ==================== 分頁 3：財報與台股供應鏈對照 ==================== -->
    <section id="tab-earnings" class="hidden space-y-5">
      <div class="card-bg rounded-2xl p-4 sm:p-5">
        <h2 class="text-lg sm:text-xl font-black text-white">美股關鍵財報與台股供應鏈連動對照</h2>
        <p class="text-sm text-slate-300 mt-1">點擊卡片可展開或收合受惠族群與台股代表性標的。</p>
      </div>
      <div id="earnings-list" class="grid grid-cols-1 md:grid-cols-2 gap-4"></div>
    </section>

    <!-- ==================== 分頁 4：大盤估值與外資水位（精準雙指標版） ==================== -->
    <section id="tab-valuation" class="hidden space-y-5">
      
      <!-- 頂部口徑與結算說明列 -->
      <div class="card-bg rounded-2xl p-4 sm:p-5 flex flex-col sm:flex-row sm:items-center justify-between gap-2">
        <div>
          <div class="flex items-center gap-2 flex-wrap">
            <span class="px-2.5 py-0.5 rounded bg-amber-500/20 text-amber-400 border border-amber-500/30 text-xs sm:text-sm font-bold">TWSE 上市集中市場</span>
            <h2 class="text-lg sm:text-xl font-black text-white">上市外資持股水位 & 大盤本益比</h2>
          </div>
          <p class="text-sm text-slate-300 mt-1">資料來源：臺灣證券交易所 (TWSE) 全體上市公司總市值加權精算（不含上櫃），每日盤後自動累積近 60 個交易日走勢。</p>
        </div>
        <span id="val-updated-badge" class="text-xs sm:text-sm px-3 py-1 rounded-lg bg-slate-800 text-amber-300 border border-slate-700 font-mono-num shrink-0">
          最新結算：--/--
        </span>
      </div>

      <!-- 雙指標卡片（順位：1.上市外資持股水位 2.上市大盤本益比） -->
      <div id="val-cards-grid" class="grid grid-cols-1 md:grid-cols-2 gap-5"></div>

      <!-- 近 60 個交易日歷史位階折線圖 -->
      <div class="card-bg rounded-2xl p-4 sm:p-5 space-y-4">
        <div class="flex flex-col lg:flex-row lg:items-center justify-between gap-3 border-b border-slate-800 pb-3.5">
          <div>
            <h3 class="text-lg font-black text-white">📈 近 60 個交易日歷史位階走勢（約 1 季 / 3 個月）</h3>
            <p class="text-xs sm:text-sm text-slate-400 mt-0.5">點擊下方按鈕切換指標，滑鼠移至或手指點選圖表可檢視每日完整數值。</p>
          </div>
          <!-- 切換指標按鈕列 -->
          <div class="flex items-center gap-2.5 flex-wrap">
            <button onclick="switchValChart('foreign_pct', this)" id="val-btn-foreign_pct" class="val-chart-btn px-3.5 py-1.5 rounded-xl text-xs sm:text-sm font-bold bg-amber-500 text-slate-950 transition">
              1. 上市外資持股水位 (%)
            </button>
            <button onclick="switchValChart('pe', this)" id="val-btn-pe" class="val-chart-btn px-3.5 py-1.5 rounded-xl text-xs sm:text-sm font-bold bg-slate-800 text-slate-200 hover:bg-slate-700 transition">
              2. 上市大盤本益比 (P/E)
            </button>
          </div>
        </div>

        <!-- 互動懸停數值顯示列 -->
        <div id="val-hover-bar" class="bg-slate-900/95 border border-slate-800 rounded-xl px-4 py-2.5 flex flex-wrap items-center justify-between gap-3 text-xs sm:text-sm">
          <span class="text-amber-400 font-bold font-mono-num" id="vh-date">最新交易日</span>
          <div class="flex flex-wrap items-center gap-5 font-mono-num">
            <span class="text-slate-300">上市外資持股水位：<strong class="text-white" id="vh-foreign">--</strong></span>
            <span class="text-slate-300">上市大盤本益比：<strong class="text-white" id="vh-pe">--</strong></span>
          </div>
        </div>

        <!-- SVG 折線圖容器 -->
        <div class="relative w-full overflow-x-auto">
          <div id="val-svg-container" class="min-w-[560px] w-full"></div>
        </div>

        <!-- 位階燈號與公式標準說明表 -->
        <div class="grid grid-cols-1 md:grid-cols-2 gap-3.5 pt-2 border-t border-slate-800/80 text-xs sm:text-sm">
          <div class="bg-slate-900/80 rounded-xl p-3.5 border border-slate-800 space-y-1">
            <div class="font-bold text-amber-400">1. 上市外資持股水位（佔上市總市值）</div>
            <div class="text-slate-300">🟢 <40.0% 偏低沉澱 ｜ 🟡 40.0~43.5% 合理水位 ｜ 🔴 >43.5% 偏高警戒</div>
            <div class="text-xs text-slate-400">公式：全體上市外資及陸資持有總市值 ÷ 全體上市公司總發行市值</div>
          </div>
          <div class="bg-slate-900/80 rounded-xl p-3.5 border border-slate-800 space-y-1">
            <div class="font-bold text-amber-400">2. 上市大盤本益比 (P/E Ratio)</div>
            <div class="text-slate-300">🟢 <16.0倍 偏低甜美 ｜ 🟡 16.0~21.0倍 合理區間 ｜ 🔴 >21.0倍 偏高警戒</div>
            <div class="text-xs text-slate-400">公式：全體上市公司總發行市值 ÷ 全體上市公司近四季稅後純益總和</div>
          </div>
        </div>
      </div>

    </section>

  </main>

  <script>
    const FALLBACK_DATA = {
      updated_at: "2026/12/05 07:00",
      version_label: "盤前早報版",
      ai_brief: {
        one_liner: "美股高檔震盪，盤面聚焦內資籌碼與雙週重磅事件節奏",
        points: [
          { title: "內資籌碼與融資風向", desc: "觀察投信與外資現貨動向，留意上市與上櫃融資餘額增減。" },
          { title: "台指期夜盤穩盤力道", desc: "夜盤收在 40,698 點 (+16點 / +0.04%)，觀察開盤權值股表現。" },
          { title: "重磅央行決議前節奏", desc: "緊盯未來 48 小時總經與美台財報時程，事件前避免過度追高。" }
        ]
      },
      us_market: {
        market_status: { is_closed: false, last_trade_date: "", label: "" },
        indices: [
          { symbol: "^DJI", name: "道瓊指數", price: 50774.94, change_pct: 0.22 },
          { symbol: "^GSPC", name: "S&P 500", price: 7297.49, change_pct: 0.19 },
          { symbol: "^IXIC", name: "那斯達克", price: 24129.50, change_pct: 0.31 },
          { symbol: "^SOX", name: "費城半導體", price: 9186.71, change_pct: 0.45 },
          { symbol: "TXN · 12/04夜盤", name: "台指期夜盤", price: 40698, change_pct: 0.04, diff_pts: 16 }
        ],
        mag7: [],
        semi: [],
        adr: [],
        macro: []
      },
      tw_chips: {
        date: "12/04",
        is_closed: false,
        status_label: "",
        institutional: { foreign: 85.2, trust: 32.4, dealer: 15.1, total: 132.7 },
        margin: { date: "12/04", status_label: "12/04 最新結算", twse_balance: 3320.5, twse_diff: 12.4, tpex_balance: 1125.8, tpex_diff: 4.2 }
      },
      market_valuation: {
        updated_date: "12/04",
        market_scope: "臺灣證券交易所 (TWSE) 上市集中市場全體市值加權統計",
        foreign_holding: { current: 42.85, diff: 0.06, min60: 41.20, max60: 43.40, trillion_ntd: 55.2 },
        pe: { current: 21.63, diff: -0.25, min60: 19.80, max60: 23.40 },
        history: [
          { date: "2026-12-04", md: "12/04", foreign_pct: 42.85, foreign_trillion: 55.2, pe: 21.63 }
        ]
      },
      upcoming_48h: [],
      calendar_weeks: [],
      earnings_chain: []
    };

    function safeNum(val, fallback = 0) {
      const n = Number(val);
      return Number.isFinite(n) ? n : fallback;
    }

    function pickList(liveList, fallbackList) {
      return (Array.isArray(liveList) && liveList.length > 0) ? liveList : fallbackList;
    }

    function formatPctColor(val) {
      const num = safeNum(val, 0);
      if (num > 0) return { text: `+${num.toFixed(2)}%`, cls: "text-rose-400 bg-rose-500/15 border-rose-500/30" };
      if (num < 0) return { text: `${num.toFixed(2)}%`, cls: "text-emerald-400 bg-emerald-500/15 border-emerald-500/30" };
      return { text: `0.00%`, cls: "text-slate-300 bg-slate-800 border-slate-700" };
    }

    function formatAmountColor(val, unit = "億") {
      const num = safeNum(val, 0);
      if (num > 0) return { text: `+${num.toFixed(1)}${unit}`, cls: "text-rose-400" };
      if (num < 0) return { text: `${num.toFixed(1)}${unit}`, cls: "text-emerald-400" };
      return { text: `0.0${unit}`, cls: "text-slate-300" };
    }

    function renderDashboard(data) {
      document.getElementById("update-badge").textContent = `更新：${data.updated_at || FALLBACK_DATA.updated_at} · ${data.version_label || '自動更新'}`;
      document.getElementById("ai-one-liner").textContent = (data.ai_brief && data.ai_brief.one_liner) ? data.ai_brief.one_liner : FALLBACK_DATA.ai_brief.one_liner;

      const usStatus = data.us_market && data.us_market.market_status;
      const usBadge = document.getElementById("us-closed-badge");
      if (usStatus && usStatus.is_closed && usStatus.label) {
        usBadge.textContent = usStatus.label;
        usBadge.classList.remove("hidden");
      } else {
        usBadge.classList.add("hidden");
      }

      // 1. 未來 48 小時即將發生
      const upcoming = pickList(data.upcoming_48h, FALLBACK_DATA.upcoming_48h);
      document.getElementById("upcoming-events").innerHTML = upcoming.map(ev => `
        <div class="bg-slate-900/95 border ${ev.hot ? 'border-amber-500/60' : 'border-slate-800'} rounded-xl p-3.5 flex flex-col justify-between">
          <div class="flex items-center justify-between gap-2 mb-2">
            <span class="font-mono-num text-sm font-bold text-amber-400">${ev.time}</span>
            <span class="text-xs px-2.5 py-0.5 rounded font-medium ${ev.hot ? 'bg-rose-500/20 text-rose-300 border border-rose-500/40' : 'bg-slate-800 text-slate-300'}">${ev.tag}</span>
          </div>
          <p class="text-[15px] font-medium text-slate-100 leading-relaxed">${ev.title}</p>
        </div>
      `).join("");

      // 2. 美股四大指數 & 台指期夜盤
      const indices = pickList(data.us_market && data.us_market.indices, FALLBACK_DATA.us_market.indices);
      document.getElementById("us-indices").innerHTML = indices.map(item => {
        const isTx = String(item.symbol || "").startsWith("TXN") || String(item.name || "").includes("台指期");
        const isStale = Boolean(item.is_stale);
        const c = isStale
          ? { text: "休市/待更新", cls: "text-slate-300 bg-slate-800 border-slate-600" }
          : formatPctColor(item.change_pct);
        const priceNum = safeNum(item.price, 0);
        const diffPts = safeNum(item.diff_pts, 0);
        const ptsText = (!isStale && isTx && item.diff_pts !== undefined) ? ` (${diffPts > 0 ? '+' : ''}${diffPts.toFixed(0)}點)` : '';
        return `
          <div class="card-bg rounded-2xl p-4 ${isTx ? 'border-amber-500/40 bg-gradient-to-b from-slate-900 to-[#131b2e]' : ''}">
            <div class="flex items-center justify-between text-sm text-slate-300 mb-1">
              <span class="font-bold text-white">${item.name}</span>
              <span class="font-mono-num text-xs ${isStale ? 'text-amber-400 font-bold' : 'text-slate-400'}">${String(item.symbol).replace('^','')}</span>
            </div>
            <div class="text-2xl sm:text-[26px] font-black font-mono-num text-white my-1.5">
              ${priceNum.toLocaleString('en-US', { minimumFractionDigits: isTx ? 0 : 2, maximumFractionDigits: isTx ? 0 : 2 })}
            </div>
            <span class="inline-block px-2.5 py-1 rounded-lg border text-xs sm:text-sm font-bold font-mono-num ${c.cls}">
              ${c.text}${ptsText}
            </span>
          </div>
        `;
      }).join("");

      // 3. 科技七巨頭 / 半導體 / ADR
      const renderMiniGrid = (list, targetId) => {
        document.getElementById(targetId).innerHTML = list.map(item => {
          const c = formatPctColor(item.change_pct);
          const priceNum = safeNum(item.price, 0);
          return `
            <div class="bg-slate-900/95 border border-slate-800 rounded-xl p-3 text-center">
              <div class="text-sm font-black text-white font-mono-num">${item.symbol}</div>
              <div class="text-[13px] text-slate-300 truncate mt-0.5">${item.name}</div>
              <div class="text-sm font-mono-num text-slate-200 mt-1">${priceNum.toFixed(2)}</div>
              <div class="mt-1.5 inline-block px-2 py-0.5 rounded border text-[13px] font-bold font-mono-num ${c.cls}">
                ${c.text}
              </div>
            </div>
          `;
        }).join("");
      };
      renderMiniGrid(pickList(data.us_market && data.us_market.mag7, FALLBACK_DATA.us_market.mag7), "us-mag7");
      renderMiniGrid(pickList(data.us_market && data.us_market.semi, FALLBACK_DATA.us_market.semi), "us-semi");
      renderMiniGrid(pickList(data.us_market && data.us_market.adr, FALLBACK_DATA.us_market.adr), "us-adr");

      // 4. 三大法人買賣超
      const chips = data.tw_chips || FALLBACK_DATA.tw_chips;
      const inst = chips.institutional || FALLBACK_DATA.tw_chips.institutional;
      document.getElementById("chips-date").textContent = `${chips.date || ''} · 億元`;

      const twBanner = document.getElementById("tw-status-banner");
      if (chips.status_label) {
        twBanner.textContent = chips.status_label;
        twBanner.classList.remove("hidden");
      } else {
        twBanner.classList.add("hidden");
      }

      const instRows = [
        { label: "外資及陸資", val: inst.foreign },
        { label: "投信", val: inst.trust },
        { label: "自營商", val: inst.dealer }
      ];
      const totalC = formatAmountColor(inst.total);
      document.getElementById("institutional-box").innerHTML = instRows.map(r => {
        const c = formatAmountColor(r.val);
        return `
          <div class="flex items-center justify-between text-base">
            <span class="text-slate-200 font-medium">${r.label}</span>
            <span class="font-mono-num font-bold text-lg ${c.cls}">${c.text}</span>
          </div>
        `;
      }).join("") + `
        <div class="border-t border-slate-700 pt-3 mt-2.5 flex items-center justify-between">
          <span class="text-base font-black text-amber-400">三大法人合計</span>
          <span class="font-mono-num font-black text-xl ${totalC.cls}">${totalC.text}</span>
        </div>
      `;

      // 5. 上市 + 上櫃融資餘額
      const margin = chips.margin || FALLBACK_DATA.tw_chips.margin;
      document.getElementById("margin-date").textContent = margin.status_label || "";
      const twseBal = safeNum(margin.twse_balance, 0);
      const tpexBal = safeNum(margin.tpex_balance, 0);
      const twseDiff = formatAmountColor(margin.twse_diff);
      const tpexDiff = formatAmountColor(margin.tpex_diff);
      document.getElementById("margin-box").innerHTML = `
        <div class="bg-slate-900/95 border border-slate-800 rounded-xl p-3.5">
          <div class="text-sm text-slate-300 mb-1">上市融資餘額</div>
          <div class="text-xl sm:text-2xl font-black font-mono-num text-white">${twseBal.toLocaleString()}億</div>
          <div class="text-sm font-mono-num font-bold mt-1.5 ${twseDiff.cls}">較前日 ${twseDiff.text}</div>
        </div>
        <div class="bg-slate-900/95 border border-slate-800 rounded-xl p-3.5">
          <div class="text-sm text-slate-300 mb-1">上櫃融資餘額</div>
          <div class="text-xl sm:text-2xl font-black font-mono-num text-white">${tpexBal > 0 ? tpexBal.toLocaleString() + '億' : '結算更新中'}</div>
          <div class="text-sm font-mono-num font-bold mt-1.5 ${tpexBal > 0 ? tpexDiff.cls : 'text-slate-400'}">${tpexBal > 0 ? '較前日 ' + tpexDiff.text : '待盤後更新'}</div>
        </div>
      `;

      // 6. 宏觀指標
      const macro = pickList(data.us_market && data.us_market.macro, FALLBACK_DATA.us_market.macro);
      document.getElementById("macro-box").innerHTML = macro.map(m => {
        const c = formatPctColor(m.change_pct);
        return `
          <div class="py-2.5 flex items-center justify-between text-[15px]">
            <span class="text-slate-200">${m.name}</span>
            <div class="flex items-center gap-3">
              <span class="font-mono-num font-bold text-white">${safeNum(m.price, 0)}</span>
              <span class="font-mono-num text-xs sm:text-sm px-2 py-0.5 rounded border ${c.cls}">${c.text}</span>
            </div>
          </div>
        `;
      }).join("");

      // 7. AI 觀點重點
      const points = pickList(data.ai_brief && data.ai_brief.points, FALLBACK_DATA.ai_brief.points);
      document.getElementById("ai-points").innerHTML = points.map(p => `
        <div class="bg-slate-900/95 border border-slate-800 rounded-xl p-4">
          <div class="text-base font-bold text-amber-400 mb-2">${p.title}</div>
          <p class="text-[15px] text-slate-200 leading-relaxed">${p.desc}</p>
        </div>
      `).join("");

      // 8. 雙週行事曆
      renderCalendar(pickList(data.calendar_weeks, FALLBACK_DATA.calendar_weeks), 'all');

      // 9. 財報與供應鏈
      const chains = pickList(data.earnings_chain, FALLBACK_DATA.earnings_chain);
      document.getElementById("earnings-list").innerHTML = chains.map((c, idx) => `
        <div class="card-bg rounded-2xl p-4 sm:p-5 cursor-pointer hover:border-amber-500/50 transition" onclick="toggleChain(${idx})">
          <div class="flex items-center justify-between flex-wrap gap-2 mb-2">
            <h3 class="text-lg font-black text-white">${c.us_stock || c.company || ''}</h3>
            <span class="text-xs sm:text-sm font-mono-num px-2.5 py-0.5 rounded bg-slate-800 text-amber-400">${c.schedule || c.time || ''}</span>
          </div>
          <p class="text-[15px] text-slate-200 leading-relaxed mb-3.5">${c.focus || ''}</p>
          <div id="chain-detail-${idx}" class="bg-slate-900/95 border border-slate-800 rounded-xl p-3.5">
            <div class="text-sm font-bold text-amber-400 mb-2.5">↳ 連動台股族群：</div>
            <div class="flex flex-wrap gap-2">
              ${(c.tw_stocks || c.stocks || []).map(s => `<span class="px-3 py-1 rounded-lg bg-slate-800 text-slate-100 text-sm font-medium">${s}</span>`).join("")}
            </div>
          </div>
        </div>
      `).join("");

      // 10. 第 4 分頁：上市外資持股水位與大盤本益比
      renderValuationTab(data.market_valuation || FALLBACK_DATA.market_valuation);
    }

    // ==================== 第 4 分頁渲染與互動邏輯 ====================
    let activeValMetric = 'foreign_pct';
    let cachedValuationData = FALLBACK_DATA.market_valuation;

    function getValSignal(metricKey, val) {
      const v = safeNum(val, 0);
      if (metricKey === 'foreign_pct') {
        if (v <= 0) return { label: "⏳ 結算中", cls: "bg-slate-800 text-slate-300 border-slate-700", warn: "警戒 >43.5%" };
        if (v < 40.0) return { label: "🟢 低水位", cls: "bg-emerald-500/20 text-emerald-300 border-emerald-500/40", warn: "保護線 <40%" };
        if (v <= 43.5) return { label: "🟡 合理水位", cls: "bg-amber-500/20 text-amber-300 border-amber-500/40", warn: "警戒 >43.5%" };
        return { label: "🔴 偏高水位", cls: "bg-rose-500/20 text-rose-300 border-rose-500/40", warn: "警戒 >43.5%" };
      }
      if (v <= 0) return { label: "⏳ 結算中", cls: "bg-slate-800 text-slate-300 border-slate-700", warn: "警戒 >21倍" };
      if (v < 16.0) return { label: "🟢 偏低甜美", cls: "bg-emerald-500/20 text-emerald-300 border-emerald-500/40", warn: "甜美 <16倍" };
      if (v <= 21.0) return { label: "🟡 合理區間", cls: "bg-amber-500/20 text-amber-300 border-amber-500/40", warn: "警戒 >21倍" };
      return { label: "🔴 偏高警戒", cls: "bg-rose-500/20 text-rose-300 border-rose-500/40", warn: "警戒 >21倍" };
    }

    function renderValuationTab(valData) {
      cachedValuationData = (valData && Array.isArray(valData.history) && valData.history.length > 0) ? valData : FALLBACK_DATA.market_valuation;
      const updBadge = document.getElementById("val-updated-badge");
      if (updBadge) {
        updBadge.textContent = `最新結算：${cachedValuationData.updated_date || '--/--'} 盤後`;
      }

      const fh = cachedValuationData.foreign_holding || {};
      const pe = cachedValuationData.pe || {};

      const cards = [
        {
          key: "foreign_pct",
          title: "1. 上市外資持股水位",
          sub: fh.trillion_ntd > 0 ? `外資持有市值約 ${fh.trillion_ntd} 兆元（佔上市集中市場總市值）` : "佔上市集中市場總發行市值比例",
          valText: `${safeNum(fh.current).toFixed(2)}%`,
          diff: safeNum(fh.diff),
          diffUnit: "%",
          min60: `${safeNum(fh.min60).toFixed(2)}%`,
          max60: `${safeNum(fh.max60).toFixed(2)}%`,
          barPct: Math.min(100, Math.max(5, ((safeNum(fh.current) - 36) / (46 - 36)) * 100))
        },
        {
          key: "pe",
          title: "2. 上市大盤本益比 (P/E)",
          sub: "全體上市公司總市值 ÷ 近四季稅後純益總和（調和加權）",
          valText: `${safeNum(pe.current).toFixed(2)} 倍`,
          diff: safeNum(pe.diff),
          diffUnit: "倍",
          min60: `${safeNum(pe.min60).toFixed(2)} 倍`,
          max60: `${safeNum(pe.max60).toFixed(2)} 倍`,
          barPct: Math.min(100, Math.max(5, ((safeNum(pe.current) - 12) / (26 - 12)) * 100))
        }
      ];

      document.getElementById("val-cards-grid").innerHTML = cards.map(c => {
        const sig = getValSignal(c.key, parseFloat(c.valText));
        const diffSign = c.diff > 0 ? `+${c.diff.toFixed(2)}` : c.diff.toFixed(2);
        const diffCls = c.diff > 0 ? "text-rose-400" : (c.diff < 0 ? "text-emerald-400" : "text-slate-400");
        return `
          <div onclick="switchValChart('${c.key}', document.getElementById('val-btn-${c.key}'))" class="card-bg rounded-2xl p-5 cursor-pointer hover:border-amber-500/50 transition flex flex-col justify-between">
            <div>
              <div class="flex items-center justify-between gap-2 mb-1.5">
                <span class="text-lg font-black text-white">${c.title}</span>
                <span class="text-xs px-2.5 py-0.5 rounded-full border font-bold shrink-0 ${sig.cls}">${sig.label}</span>
              </div>
              <div class="text-xs sm:text-sm text-slate-400 mb-3">${c.sub}</div>
              <div class="text-3xl sm:text-4xl font-black font-mono-num text-white my-1.5">${c.valText}</div>
              <div class="flex items-center justify-between text-xs sm:text-sm font-mono-num mt-2">
                <span class="${diffCls} font-bold">較前日 ${diffSign}${c.diffUnit}</span>
                <span class="text-slate-400">${sig.warn}</span>
              </div>
            </div>
            <div class="mt-4 pt-3 border-t border-slate-800/80">
              <div class="w-full h-2 bg-slate-800 rounded-full overflow-hidden mb-1.5">
                <div class="h-full bg-gradient-to-r from-emerald-400 via-amber-400 to-rose-500 rounded-full" style="width: ${c.barPct}%"></div>
              </div>
              <div class="flex justify-between text-xs text-slate-400 font-mono-num">
                <span>區間低點: ${c.min60}</span>
                <span>區間高點: ${c.max60}</span>
              </div>
            </div>
          </div>
        `;
      }).join("");

      renderValSvgChart(activeValMetric);
    }

    function switchValChart(metricKey, btnEl) {
      activeValMetric = metricKey;
      document.querySelectorAll('.val-chart-btn').forEach(btn => {
        btn.className = "val-chart-btn px-3.5 py-1.5 rounded-xl text-xs sm:text-sm font-bold bg-slate-800 text-slate-200 hover:bg-slate-700 transition";
      });
      if (btnEl) {
        btnEl.className = "val-chart-btn px-3.5 py-1.5 rounded-xl text-xs sm:text-sm font-bold bg-amber-500 text-slate-950 transition";
      }
      renderValSvgChart(metricKey);
    }

    function updateValHoverBar(idx) {
      const hist = cachedValuationData.history || [];
      if (!hist.length) return;
      const item = hist[idx] || hist[hist.length - 1];
      document.getElementById("vh-date").textContent = `日期：${item.date || item.md}`;
      document.getElementById("vh-foreign").textContent = `${safeNum(item.foreign_pct).toFixed(2)}%`;
      document.getElementById("vh-pe").textContent = `${safeNum(item.pe).toFixed(2)} 倍`;
    }

    function renderValSvgChart(metricKey) {
      const hist = cachedValuationData.history || [];
      const container = document.getElementById("val-svg-container");
      if (!hist.length || !container) return;

      updateValHoverBar(hist.length - 1);

      const metaMap = {
        foreign_pct: { label: "上市外資持股水位 (%)", unit: "%", highLine: 43.5, lowLine: 40.0, highText: "偏高警戒 43.5%", lowText: "低水位線 40.0%" },
        pe: { label: "上市大盤本益比 (倍)", unit: "倍", highLine: 21.0, lowLine: 16.0, highText: "偏高警戒 21.0倍", lowText: "偏低甜美 16.0倍" }
      };
      const meta = metaMap[metricKey] || metaMap.foreign_pct;

      const vals = hist.map(d => safeNum(d[metricKey], 0));
      const allNums = [...vals, meta.highLine, meta.lowLine].filter(n => n > 0);
      const rawMin = Math.min(...allNums);
      const rawMax = Math.max(...allNums);
      const pad = (rawMax - rawMin) * 0.18 || 0.5;
      const minY = Math.max(0, rawMin - pad);
      const maxY = rawMax + pad;

      const W = 820;
      const H = 250;
      const padL = 56;
      const padR = 30;
      const padT = 22;
      const padB = 34;
      const plotW = W - padL - padR;
      const plotH = H - padT - padB;

      const getX = (i) => hist.length === 1 ? padL + plotW / 2 : padL + (i / (hist.length - 1)) * plotW;
      const getY = (v) => padT + plotH - ((v - minY) / (maxY - minY)) * plotH;

      const pts = vals.map((v, i) => `${getX(i).toFixed(1)},${getY(v).toFixed(1)}`).join(" ");
      const areaPts = `${getX(0).toFixed(1)},${(padT + plotH).toFixed(1)} ${pts} ${getX(vals.length - 1).toFixed(1)},${(padT + plotH).toFixed(1)}`;

      const highY = getY(meta.highLine);
      const lowY = getY(meta.lowLine);

      const step = Math.max(1, Math.floor((hist.length - 1) / 5));
      let xLabelsSvg = "";
      for (let i = 0; i < hist.length; i += step) {
        xLabelsSvg += `<text x="${getX(i).toFixed(1)}" y="${H - 10}" fill="#94a3b8" font-size="11" text-anchor="middle" font-family="JetBrains Mono">${hist[i].md}</text>`;
      }
      if ((hist.length - 1) % step !== 0) {
        const lastI = hist.length - 1;
        xLabelsSvg += `<text x="${getX(lastI).toFixed(1)}" y="${H - 10}" fill="#fbbf24" font-size="11" font-weight="bold" text-anchor="middle" font-family="JetBrains Mono">${hist[lastI].md}</text>`;
      }

      let yGridSvg = "";
      for (let g = 0; g <= 3; g++) {
        const yVal = minY + ((maxY - minY) * g) / 3;
        const yPos = getY(yVal);
        yGridSvg += `
          <line x1="${padL}" y1="${yPos.toFixed(1)}" x2="${W - padR}" y2="${yPos.toFixed(1)}" stroke="#1e293b" stroke-width="1" />
          <text x="${padL - 8}" y="${(yPos + 4).toFixed(1)}" fill="#64748b" font-size="11" text-anchor="end" font-family="JetBrains Mono">${yVal.toFixed(2)}</text>
        `;
      }

      const sliceW = hist.length > 1 ? plotW / (hist.length - 1) : plotW;
      const hoverZones = vals.map((v, i) => {
        const cx = getX(i);
        const cy = getY(v);
        const rx = Math.max(padL, cx - sliceW / 2);
        const rw = Math.min(W - padR - rx, sliceW);
        const isLast = i === vals.length - 1;
        return `
          <g class="cursor-pointer" onmouseenter="updateValHoverBar(${i})" onclick="updateValHoverBar(${i})">
            <rect x="${rx.toFixed(1)}" y="${padT}" width="${Math.max(6, rw).toFixed(1)}" height="${plotH}" fill="transparent" />
            <circle cx="${cx.toFixed(1)}" cy="${cy.toFixed(1)}" r="${isLast ? 5.5 : 3}" fill="${isLast ? '#f59e0b' : '#38bdf8'}" stroke="#090d16" stroke-width="1.5" />
          </g>
        `;
      }).join("");

      container.innerHTML = `
        <svg viewBox="0 0 ${W} ${H}" class="w-full h-auto select-none">
          <defs>
            <linearGradient id="valAreaGrad" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stop-color="#f59e0b" stop-opacity="0.28" />
              <stop offset="100%" stop-color="#f59e0b" stop-opacity="0.0" />
            </linearGradient>
          </defs>
          ${yGridSvg}
          <line x1="${padL}" y1="${highY.toFixed(1)}" x2="${W - padR}" y2="${highY.toFixed(1)}" stroke="#f43f5e" stroke-width="1.2" stroke-dasharray="5,4" />
          <text x="${W - padR - 4}" y="${(highY - 5).toFixed(1)}" fill="#fb7185" font-size="11" text-anchor="end" font-weight="bold">${meta.highText}</text>
          <line x1="${padL}" y1="${lowY.toFixed(1)}" x2="${W - padR}" y2="${lowY.toFixed(1)}" stroke="#10b981" stroke-width="1.2" stroke-dasharray="5,4" />
          <text x="${W - padR - 4}" y="${(lowY - 5).toFixed(1)}" fill="#34d399" font-size="11" text-anchor="end" font-weight="bold">${meta.lowText}</text>
          ${hist.length > 1 ? `<polygon points="${areaPts}" fill="url(#valAreaGrad)" /><polyline fill="none" stroke="#f59e0b" stroke-width="2.6" stroke-linejoin="round" stroke-linecap="round" points="${pts}" />` : ''}
          ${xLabelsSvg}
          ${hoverZones}
        </svg>
      `;
    }

    function renderCalendar(weeks, filterType) {
      document.getElementById("calendar-grid").innerHTML = weeks.map(w => `
        <div class="card-bg rounded-2xl p-4 sm:p-5 space-y-3.5">
          <h3 class="text-lg font-black text-amber-400 border-b border-slate-800 pb-2.5">${w.week_label || w.week_title || ''}</h3>
          <div class="space-y-3.5">
            ${(w.days || []).map(d => {
              const rawItems = d.events || d.items || [];
              const filteredItems = rawItems.filter(i => {
                if (filterType === 'hot') return Boolean(i.hot) || i.type === 'hot' || d.status === 'hot';
                if (filterType === 'EARNINGS') return i.type === 'EARNINGS';
                return true;
              });
              if (filteredItems.length === 0) return '';
              const isPast = Boolean(d.is_past) || d.status === 'past';
              const isToday = Boolean(d.is_today) || d.status === 'today';
              const isHot = rawItems.some(x => x.hot) || d.status === 'hot';
              return `
                <div class="rounded-xl p-3.5 border ${isToday ? 'border-amber-400 bg-amber-500/10' : isHot ? 'border-rose-500/50 bg-rose-500/5' : 'border-slate-800 bg-slate-900/80'} ${isPast ? 'opacity-60' : ''}">
                  <div class="flex items-center justify-between mb-2.5">
                    <div class="flex items-center gap-2 flex-wrap">
                      <span class="font-mono-num font-black text-base ${isToday ? 'text-amber-400' : 'text-white'}">${d.date}</span>
                    </div>
                    ${isToday ? '<span class="text-xs px-2 py-0.5 rounded bg-amber-400 text-slate-950 font-black">TODAY</span>' : ''}
                    ${isHot ? '<span class="text-xs px-2 py-0.5 rounded bg-rose-500 text-white font-black">決戰日</span>' : ''}
                  </div>
                  <ul class="space-y-2">
                    ${filteredItems.map(it => `
                      <li class="flex items-start gap-2.5 text-[15px]">
                        <span class="font-mono-num text-amber-400 font-bold shrink-0 w-14">${it.time}</span>
                        <span class="text-slate-100 leading-relaxed">${it.title || it.text || ''}</span>
                      </li>
                    `).join("")}
                  </ul>
                </div>
              `;
            }).join("")}
          </div>
        </div>
      `).join("");
    }

    let currentData = FALLBACK_DATA;

    function filterCalendar(type, btnEl) {
      document.querySelectorAll('.cal-filter').forEach(btn => {
        btn.className = "cal-filter px-3.5 py-2 rounded-xl text-sm font-bold bg-slate-800 text-slate-200 hover:bg-slate-700";
      });
      if (btnEl) {
        btnEl.className = "cal-filter px-3.5 py-2 rounded-xl text-sm font-bold bg-amber-500 text-slate-950";
      }
      renderCalendar(pickList(currentData.calendar_weeks, FALLBACK_DATA.calendar_weeks), type);
    }

    function toggleChain(idx) {
      const el = document.getElementById(`chain-detail-${idx}`);
      if (el) el.classList.toggle('hidden');
    }

    function switchTab(tab, btnEl) {
      ['brief', 'calendar', 'earnings', 'valuation'].forEach(t => {
        const panel = document.getElementById(`tab-${t}`);
        const btn = document.getElementById(`btn-${t}`);
        if (panel) panel.classList.add('hidden');
        if (btn) btn.className = "tab-inactive px-4 py-2.5 rounded-xl text-[15px] sm:text-base transition whitespace-nowrap";
      });
      const activePanel = document.getElementById(`tab-${tab}`);
      if (activePanel) activePanel.classList.remove('hidden');
      if (btnEl) {
        btnEl.className = "tab-active px-4 py-2.5 rounded-xl text-[15px] sm:text-base transition whitespace-nowrap";
      }
    }

    async function init() {
      try {
        const res = await fetch('./data.json?t=' + Date.now());
        if (res.ok) {
          const liveData = await res.json();
          currentData = { ...FALLBACK_DATA, ...liveData };
        }
      } catch (e) {
        console.log("讀取 data.json 失敗，改用預設資料", e);
      }
      renderDashboard(currentData);
    }

    init();
  </script>
</body>
</html>
