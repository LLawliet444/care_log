const state = {
  dashboard: null,
  activeTab: "home",
};

const symptomIcons = {
  pain: "bi-emoji-frown",
  bloating: "bi-circle-square",
  vomiting: "bi-emoji-dizzy",
  gas: "bi-wind",
  bowel_movement: "bi-badge-wc",
};

const avatarMap = {
  hero: "/static/assets/grandma-avatar.png",
  mom: "/static/assets/mom-avatar.png",
  brother: "/static/assets/brother-avatar.png",
};

const homeView = document.querySelector("#home-view");
const recordsView = document.querySelector("#records-view");
const foodView = document.querySelector("#food-view");
const profileView = document.querySelector("#profile-view");
const overlayRoot = document.querySelector("#overlay-root");
const sheetTitle = document.querySelector("#sheet-title");
const sheetSubtitle = document.querySelector("#sheet-subtitle");
const sheetBody = document.querySelector("#sheet-body");

document.querySelectorAll(".nav-item").forEach((button) => {
  button.addEventListener("click", () => switchTab(button.dataset.tab));
});

document.querySelectorAll("[data-close-overlay]").forEach((node) => {
  node.addEventListener("click", closeOverlay);
});

document.querySelector("#quick-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const formData = new FormData(event.currentTarget);
  const payload = Object.fromEntries(formData.entries());
  await postJSON("/api/quick-record", payload);
  event.currentTarget.reset();
  switchTab("home");
});

document.querySelector("#message-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const formData = new FormData(event.currentTarget);
  const payload = Object.fromEntries(formData.entries());
  await postJSON("/api/messages", payload);
  event.currentTarget.reset();
  switchTab("profile");
});

async function init() {
  const dashboard = await fetchJSON("/api/dashboard");
  renderDashboard(dashboard);
}

async function fetchJSON(url) {
  const response = await fetch(url);
  return response.json();
}

async function postJSON(url, payload = {}) {
  const response = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  const data = await response.json();
  if (data.patient) {
    renderDashboard(data);
  } else if (data.summary) {
    state.dashboard.summary = data.summary;
    state.dashboard.risk = data.risk;
    renderDashboard(state.dashboard);
  }
  return data;
}

function switchTab(tab) {
  state.activeTab = tab;
  document.querySelectorAll(".tab-panel").forEach((panel) => panel.classList.remove("is-active"));
  document.querySelector(`#tab-${tab}`).classList.add("is-active");
  document.querySelectorAll(".nav-item").forEach((item) => item.classList.toggle("is-active", item.dataset.tab === tab));
}

function renderDashboard(dashboard) {
  state.dashboard = dashboard;
  renderHome();
  renderRecords();
  renderFood();
  renderProfile();
}

function renderHome() {
  const { patient, stage, progress, stages, record, risk, summary, symptom_meta: meta } = state.dashboard;
  homeView.innerHTML = `
    <header class="hero">
      <img class="hero-avatar" src="${avatarMap.hero}" alt="外婆头像" />
      <div class="hero-text">
        <h1>${patient.caregiver_greeting} <i class="bi bi-sun"></i></h1>
        <p>${patient.subtitle}</p>
      </div>
      <button class="hero-side-button"><i class="bi bi-people-fill"></i>${patient.family_group}</button>
    </header>

    <section class="home-card">
      <div class="journey-top">
        <h2>恢复第 <strong>${patient.day}</strong> 天 / ${patient.plan_days}天恢复计划</h2>
        <button class="tiny-link button-link" id="open-plan">查看完整计划 <i class="bi bi-chevron-right"></i></button>
      </div>
      <div class="progress-strip">
        ${progress
          .map(
            (item) =>
              item.kind === "ellipsis"
                ? `<div class="progress-ellipsis">…</div>`
                : `
            <div class="progress-node ${item.done ? "is-done" : ""} ${item.active ? "is-active" : ""}">
              <span>${item.day}</span>
            </div>`
          )
          .join("")}
      </div>
      <div class="stage-tabs">
        ${stages
          .map(
            (item) => `
            <div class="stage-chip ${item.active ? "active" : ""}">
              <strong>${item.title}</strong>
              <span>${item.range}</span>
            </div>`
          )
          .join("")}
      </div>
    </section>

    <section class="home-card">
      <div class="stage-body">
        <img class="stage-photo" src="/static/assets/congee-bowl.png" alt="半流食餐食" />
        <div class="stage-copy">
          <div class="tagline"><i class="bi bi-heart-pulse"></i>${stage.headline}</div>
          <h3>${stage.title}</h3>
          <p class="subtle">${stage.description}</p>
          <div class="advice-grid">
            <div class="mini-card">
              <h4><i class="bi bi-sun"></i> 今日建议</h4>
              <ul>${stage.advice.map((line) => `<li>${line}</li>`).join("")}</ul>
            </div>
            <div class="mini-card">
              <h4><i class="bi bi-exclamation-octagon"></i> 注意避免</h4>
              <ul>${stage.avoid.map((line) => `<li>${line}</li>`).join("")}</ul>
            </div>
          </div>
        </div>
      </div>
      <button class="recipe-button" id="open-food-guide"><i class="bi bi-bowl-hot"></i>查看推荐食谱与饮食进阶 <i class="bi bi-chevron-right"></i></button>
    </section>

    <section class="home-card">
      <div class="section-title">
        <div>
          <h2>今日症状打卡</h2>
          <p>记录一下外婆身体状况</p>
        </div>
        <div class="tiny-link">记录历史 <i class="bi bi-chevron-right"></i></div>
      </div>
      <div class="symptom-grid">
        ${Object.entries(record.symptoms)
          .map(
            ([key, value]) => `
            <button class="symptom-tile" data-symptom="${key}">
              <div class="symptom-icon"><i class="bi ${symptomIcons[key]}"></i></div>
              <div class="symptom-label">${meta[key].label}</div>
              <div class="symptom-value">${value}</div>
            </button>`
          )
          .join("")}
      </div>
      <div class="note-strip"><i class="bi bi-feather"></i>${record.reaction_note}</div>
    </section>

    <section class="summary-card">
      <div class="summary-header">
        <div>
          <h3>家属同步</h3>
          <p>今天的情况一目了然</p>
        </div>
        <button class="summary-button" id="generate-summary"><i class="bi bi-card-text"></i>生成今日摘要</button>
      </div>
      <div class="summary-grid">
        <div class="summary-cell">
          <h4><i class="bi bi-bowl-hot"></i> 饮食情况</h4>
          <p>${summary.diet}</p>
          <span class="pill">${stage.title}为主</span>
        </div>
        <div class="summary-cell">
          <h4><i class="bi bi-heart"></i> 症状概况</h4>
          <p>${summary.symptom}</p>
          <span class="pill">整体平稳</span>
        </div>
        <div class="summary-cell">
          <h4><i class="bi bi-badge-wc"></i> 排便情况</h4>
          <p>${summary.bowel}</p>
          <span class="pill">继续观察</span>
        </div>
        <div class="summary-cell">
          <h4><i class="bi bi-journal-check"></i> 今日建议</h4>
          <p>${summary.advice}</p>
          <span class="pill">方便发给家人</span>
        </div>
      </div>
    </section>

    <section class="home-card messages-card">
      <div class="section-title">
        <div>
          <h2>家人留言</h2>
          <p>让照护这件事，不是一个人扛着。</p>
        </div>
      </div>
      <div class="messages-list">
        ${record.messages
          .map((message, index) => {
            const avatar = index % 2 === 0 ? avatarMap.mom : avatarMap.brother;
            return `
            <div class="message-row">
              <img class="message-avatar" src="${avatar}" alt="${message.author}" />
              <div class="message-meta">
                <strong>${message.author}（${message.relation}）</strong>
                <span>${message.text}</span>
              </div>
              <div class="message-time">${message.time}</div>
            </div>`;
          })
          .join("")}
      </div>
    </section>

    <section class="alert-card ${risk.tone}">
      <div class="alert-icon"><i class="bi ${risk.tone === "red" ? "bi-shield-exclamation" : "bi-shield-check"}"></i></div>
      <div class="alert-copy">
        <h3>${risk.level}</h3>
        <p>${risk.message}</p>
      </div>
    </section>
  `;

  homeView.querySelectorAll(".symptom-tile").forEach((button) => {
    button.addEventListener("click", () => cycleSymptom(button.dataset.symptom));
  });
  homeView.querySelector("#generate-summary").addEventListener("click", () => postJSON("/api/summary"));
  homeView.querySelector("#open-plan").addEventListener("click", openPlanOverlay);
  homeView.querySelector("#open-food-guide").addEventListener("click", openFoodGuideOverlay);
}

function renderRecords() {
  const { record } = state.dashboard;
  recordsView.innerHTML = `
    <div class="record-item">
      <strong>最近饭后反应</strong>
      <p>${record.reaction_note}</p>
    </div>
    ${record.history
      .map(
        (item) => `
        <div class="record-item">
          <strong>${item.label}</strong>
          <p>${item.summary}</p>
        </div>`
      )
      .join("")}
  `;
}

function renderFood() {
  const { record, stage } = state.dashboard;
  foodView.innerHTML = `
    <div class="stack-card">
      <strong>${stage.title}</strong>
      <p class="subtle">这几天先按阶段走，别靠感觉猛加餐。</p>
      ${record.meals
        .map(
          (meal) => `
          <div class="meal-row">
            <strong>${meal.time} · ${meal.name}</strong>
            <p>${meal.amount}，${meal.reaction}</p>
          </div>`
        )
        .join("")}
    </div>
  `;
}

function renderProfile() {
  const { profile, updated_at } = state.dashboard;
  profileView.innerHTML = `
    <div class="stack-card">
      <div class="profile-row">
        <strong>主要照护者</strong>
        <p>${profile.caregiver_name} · ${profile.relation}</p>
      </div>
      <div class="profile-row">
        <strong>同步方式</strong>
        <p>${profile.contact_mode}</p>
      </div>
      <div class="profile-row">
        <strong>最近更新时间</strong>
        <p>${new Date(updated_at).toLocaleString("zh-CN")}</p>
      </div>
    </div>
  `;
}

function openOverlay({ title, subtitle, bodyHtml }) {
  sheetTitle.textContent = title;
  sheetSubtitle.textContent = subtitle || "";
  sheetBody.innerHTML = bodyHtml;
  overlayRoot.hidden = false;
  document.body.classList.add("overlay-open");
}

function closeOverlay() {
  overlayRoot.hidden = true;
  document.body.classList.remove("overlay-open");
}

function openPlanOverlay() {
  const { plan_days: planDays, patient } = state.dashboard;
  const bodyHtml = `
    <div class="sheet-stack">
      ${planDays
        .map(
          (item) => `
          <button class="plan-day-card ${item.active ? "active" : ""}" data-plan-day="${item.day}" type="button">
            <div class="plan-day-top">
              <div class="plan-badge ${item.done ? "done" : item.active ? "active" : ""}">第 ${item.day} 天</div>
              <div class="plan-stage">${item.stage}</div>
            </div>
            <h3>${item.focus}</h3>
            <p class="subtle">${item.diet}</p>
            <ul class="plan-task-list">
              ${item.tasks.map((task) => `<li>${task}</li>`).join("")}
            </ul>
          </button>`
        )
        .join("")}
    </div>
  `;
  openOverlay({
    title: "14 天完整恢复计划",
    subtitle: `${patient.name}出院后的家庭照护节奏，重点是稳，不是快。`,
    bodyHtml,
  });
  sheetBody.querySelectorAll("[data-plan-day]").forEach((button) => {
    button.addEventListener("click", async () => {
      await postJSON("/api/day", { day: Number(button.dataset.planDay) });
      closeOverlay();
      switchTab("home");
    });
  });
}

function openFoodGuideOverlay() {
  const { food_guide: guide } = state.dashboard;
  const bodyHtml = `
    <div class="sheet-stack">
      ${guide
        .map(
          (section) => `
          <article class="food-guide-card ${section.active ? "active" : ""}">
            <div class="plan-day-top">
              <div class="plan-badge ${section.active ? "active" : ""}">${section.title}</div>
              <div class="plan-stage">${section.days}</div>
            </div>
            <div class="food-columns">
              <div>
                <h3>推荐吃</h3>
                <div class="chip-list">
                  ${section.recommended.map((item) => `<span class="food-chip ok">${item}</span>`).join("")}
                </div>
              </div>
              <div>
                <h3>先别吃</h3>
                <div class="chip-list">
                  ${section.avoid.map((item) => `<span class="food-chip avoid">${item}</span>`).join("")}
                </div>
              </div>
            </div>
            <div class="recipe-list">
              ${section.recipes
                .map(
                  (recipe) => `
                  <div class="recipe-item">
                    <strong>${recipe.name}</strong>
                    <p>${recipe.desc}</p>
                  </div>`
                )
                .join("")}
            </div>
            <div class="advance-rule"><i class="bi bi-arrow-up-right-circle"></i>${section.advance_rule}</div>
          </article>`
        )
        .join("")}
    </div>
  `;
  openOverlay({
    title: "推荐食谱与饮食进阶",
    subtitle: "每次只前进一步，哪怕慢一点，也比反复折返轻松。",
    bodyHtml,
  });
}

async function cycleSymptom(key) {
  const meta = state.dashboard.symptom_meta[key];
  const current = state.dashboard.record.symptoms[key];
  const currentIndex = meta.options.indexOf(current);
  const next = meta.options[(currentIndex + 1) % meta.options.length];
  await postJSON("/api/checkin", { key, value: next });
}

init();
