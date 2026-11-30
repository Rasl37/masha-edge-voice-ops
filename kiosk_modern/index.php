<?php header("Content-Type: text/html; charset=utf-8", true); ?>
<!DOCTYPE html>
<html lang="ru">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>ЧКИ РУК — Интерактивный киоск Маши</title>
<style>
  *, *::before, *::after { box-sizing: border-box; user-select: none; -webkit-user-select: none; }
  html, body {
    margin: 0;
    padding: 0;
    width: 100vw;
    height: 100vh;
    overflow: hidden;
    font-family: 'Segoe UI', -apple-system, BlinkMacSystemFont, Roboto, Arial, sans-serif;
    color: #1E1B3A;
    background:
      radial-gradient(circle at 8% 12%, rgba(240, 110, 45, 0.14) 0%, transparent 38%),
      radial-gradient(circle at 92% 14%, rgba(56, 34, 104, 0.16) 0%, transparent 42%),
      radial-gradient(circle at 84% 92%, rgba(240, 110, 45, 0.10) 0%, transparent 36%),
      linear-gradient(145deg, #F5F7FC 0%, #ECEAF8 52%, #F6F1F8 100%);
  }

  .app {
    display: flex;
    flex-direction: column;
    width: 100%;
    height: 100%;
    padding: clamp(16px, 2.2vh, 28px) clamp(24px, 3vw, 48px) clamp(14px, 2vh, 24px);
    gap: clamp(10px, 1.6vh, 20px);
  }
.header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 20px;
    background: rgba(255, 255, 255, 0.96);
    border: 1px solid rgba(56, 34, 104, 0.10);
    border-radius: 22px;
    padding: clamp(10px, 1.4vh, 16px) clamp(18px, 2vw, 28px);
    box-shadow: 0 8px 24px rgba(34, 24, 72, 0.06);
    flex-shrink: 0;
  }

  .brand {
    display: flex;
    align-items: center;
    gap: 16px;
    min-width: 0;
  }
  .brand-logo {
    width: 56px;
    height: 56px;
    flex-shrink: 0;
    border-radius: 16px;
    background: linear-gradient(135deg, #382268 0%, #523396 100%);
    display: flex;
    align-items: center;
    justify-content: center;
    box-shadow: 0 6px 16px rgba(56, 34, 104, 0.22);
  }
  .brand-text h1 {
    margin: 0;
    font-size: clamp(17px, 1.35vw, 22px);
    font-weight: 800;
    color: #291852;
    letter-spacing: -0.2px;
    line-height: 1.15;
    text-transform: none;
    text-align: left;
    width: auto;
    height: auto;
  }
  .brand-text p {
    margin: 3px 0 0;
    font-size: clamp(12px, 0.9vw, 14px);
    color: #5E597A;
    font-weight: 500;
  }

  .location-pill {
    display: inline-flex;
    align-items: center;
    gap: 10px;
    padding: 10px 20px;
    border-radius: 999px;
    background: linear-gradient(135deg, rgba(56, 34, 104, 0.07), rgba(240, 110, 45, 0.09));
    border: 1px solid rgba(56, 34, 104, 0.12);
    font-size: clamp(13px, 1vw, 15px);
    font-weight: 700;
    color: #382268;
    white-space: nowrap;
  }
  .pulse-dot {
    width: 10px;
    height: 10px;
    border-radius: 50%;
    background: #F06E2D;
    box-shadow: 0 0 0 4px rgba(240, 110, 45, 0.22);
  }

  .clock-box {
    text-align: right;
    flex-shrink: 0;
  }
  .clock-time {
    font-size: clamp(26px, 2.2vw, 36px);
    font-weight: 800;
    color: #291852;
    line-height: 1;
    font-variant-numeric: tabular-nums;
    letter-spacing: -0.5px;
  }
  .clock-date {
    margin-top: 4px;
    font-size: clamp(12px, 0.9vw, 14px);
    font-weight: 600;
    color: #6B6588;
  }
.hero {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 16px;
    padding: 2px 6px;
    flex-shrink: 0;
  }
  .hero-title {
    margin: 0;
    font-size: clamp(22px, 2.1vw, 34px);
    font-weight: 800;
    color: #1F1740;
    letter-spacing: -0.4px;
  }
  .hero-title span {
    color: #E85D1F;
  }
  .voice-wave {
    display: inline-flex;
    align-items: center;
    gap: 5px;
    padding: 8px 16px;
    border-radius: 14px;
    background: rgba(255, 255, 255, 0.72);
    border: 1px solid rgba(56, 34, 104, 0.10);
    font-size: 14px;
    font-weight: 600;
    color: #382268;
  }
  .wave-bars {
    display: inline-flex;
    align-items: center;
    gap: 3px;
    height: 18px;
  }
  .wave-bars i {
    display: block;
    width: 3px;
    border-radius: 3px;
    background: linear-gradient(180deg, #F06E2D, #523396);
  }
  .wave-bars i:nth-child(1) { height: 7px; }
  .wave-bars i:nth-child(2) { height: 15px; }
  .wave-bars i:nth-child(3) { height: 11px; }
  .wave-bars i:nth-child(4) { height: 16px; }
  .wave-bars i:nth-child(5) { height: 8px; }
.grid {
    flex: 1;
    min-height: 0;
    display: grid;
    grid-template-columns: repeat(2, 1fr);
    grid-template-rows: repeat(4, 1fr);
    gap: clamp(12px, 1.4vh, 20px) clamp(14px, 1.6vw, 24px);
  }

  .card {
    position: relative;
    display: flex;
    align-items: center;
    gap: clamp(14px, 1.4vw, 22px);
    padding: clamp(14px, 1.6vh, 24px) clamp(18px, 1.8vw, 28px);
    border-radius: 24px;
    background: rgba(255, 255, 255, 0.96);
    border: 1.5px solid rgba(56, 34, 104, 0.10);
    box-shadow: 0 10px 24px rgba(34, 24, 72, 0.06);
    text-decoration: none;
    color: inherit;
    cursor: pointer;
    overflow: hidden;
  }
  .card:hover {
    border-color: rgba(240, 110, 45, 0.45);
    box-shadow: 0 14px 30px rgba(56, 34, 104, 0.11);
  }
  .card:active {
    transform: scale(0.98);
  }

  .card.featured {
    background: linear-gradient(135deg, rgba(255, 255, 255, 0.94) 0%, rgba(255, 243, 236, 0.92) 100%);
    border-color: rgba(240, 110, 45, 0.30);
  }

  .card-icon {
    width: clamp(58px, 4.6vw, 80px);
    height: clamp(58px, 4.6vw, 80px);
    border-radius: 22px;
    display: flex;
    align-items: center;
    justify-content: center;
    flex-shrink: 0;
    box-shadow: 0 10px 22px rgba(28, 20, 60, 0.14);
  }
  .card-icon svg {
    width: 54%;
    height: 54%;
  }

  .ic-orange  { background: linear-gradient(135deg, #F47A38, #DF521B); color: #fff; }
  .ic-purple  { background: linear-gradient(135deg, #5A35A5, #382268); color: #fff; }
  .ic-teal    { background: linear-gradient(135deg, #14B8A6, #0F766E); color: #fff; }
  .ic-amber   { background: linear-gradient(135deg, #F59E0B, #D97706); color: #fff; }
  .ic-rose    { background: linear-gradient(135deg, #F43F5E, #BE123C); color: #fff; }
  .ic-violet  { background: linear-gradient(135deg, #8B5CF6, #5B21B6); color: #fff; }
  .ic-sky     { background: linear-gradient(135deg, #0EA5E9, #0369A1); color: #fff; }
  .ic-emerald { background: linear-gradient(135deg, #10B981, #047857); color: #fff; }

  .card-body {
    flex: 1;
    min-width: 0;
  }
  .card-title {
    font-size: clamp(18px, 1.45vw, 25px);
    font-weight: 800;
    color: #211645;
    line-height: 1.2;
    margin-bottom: 6px;
  }
  .card-desc {
    font-size: clamp(13px, 1vw, 16px);
    font-weight: 500;
    color: #5F5A7B;
    line-height: 1.32;
  }

  .card-arrow {
    width: 36px;
    height: 36px;
    border-radius: 12px;
    background: rgba(56, 34, 104, 0.06);
    color: #4D358A;
    display: flex;
    align-items: center;
    justify-content: center;
    flex-shrink: 0;
  }
.footer-bar {
    display: flex;
    align-items: center;
    gap: 10px;
    flex-wrap: nowrap;
    padding: clamp(8px, 1vh, 12px) 18px;
    margin-right: 215px;
    border-radius: 18px;
    background: rgba(255, 255, 255, 0.96);
    border: 1px solid rgba(56, 34, 104, 0.09);
    flex-shrink: 0;
    overflow: hidden;
  }
  .footer-label {
    font-size: clamp(13px, 0.95vw, 15px);
    font-weight: 800;
    color: #382268;
    white-space: nowrap;
    margin-right: 4px;
  }
  .chip {
    padding: 7px 14px;
    border-radius: 999px;
    background: rgba(56, 34, 104, 0.06);
    border: 1px solid rgba(56, 34, 104, 0.10);
    font-size: clamp(12px, 0.88vw, 14px);
    font-weight: 600;
    color: #2E2356;
    white-space: nowrap;
  }
  @media (max-width: 1450px) {
    .footer-bar .chip:nth-child(6) { display: none; }
  }
  @media (max-width: 1220px) {
    .footer-bar .chip:nth-child(5) { display: none; }
  }
  @media (max-width: 1060px) {
    .footer-bar .chip:nth-child(4) { display: none; }
  }
  @media (max-width: 820px) {
    .footer-bar .chip:nth-child(3) { display: none; }
  }
</style>
</head>
<body>
<div class="app">
  <header class="header">
    <div class="brand">
      <div class="brand-logo" aria-hidden="true">
        <svg viewBox="0 0 64 64" fill="none" width="38" height="38">
          <path d="M8 23L32 12L56 23L32 34L8 23Z" fill="#F06E2D"/>
          <path d="M18 28V40C18 45 24.3 49 32 49C39.7 49 46 45 46 40V28L32 34.5L18 28Z" fill="#FFFFFF" fill-opacity="0.95"/>
          <path d="M52 25V39" stroke="#F06E2D" stroke-width="3.5" stroke-linecap="round"/>
          <circle cx="52" cy="42" r="3" fill="#F06E2D"/>
        </svg>
      </div>
      <div class="brand-text">
        <h1>Чебоксарский кооперативный институт</h1>
        <p>Филиал Российского университета кооперации (ЧКИ РУК)</p>
      </div>
    </div>

    <div class="location-pill">
      <span class="pulse-dot"></span>
      <span>Робот-консультант Маша</span>
    </div>

    <div class="clock-box">
      <div class="clock-time" id="kiosk-clock">--:--</div>
      <div class="clock-date" id="kiosk-date">Загрузка даты...</div>
    </div>
  </header>

  <section class="hero">
    <h2 class="hero-title">Здравствуйте! <span>Спросите меня голосом</span> или выберите раздел</h2>
    <div class="voice-wave">
      <span class="wave-bars" aria-hidden="true"><i></i><i></i><i></i><i></i><i></i></span>
      <span>Микрофон активен</span>
    </div>
  </section>

  <main class="grid">
    <a class="card featured" href="handchunk.php">
      <div class="card-icon ic-orange">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
          <path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/>
          <circle cx="9" cy="7" r="4"/>
          <path d="M19 8v6"/><path d="M22 11h-6"/>
        </svg>
      </div>
      <div class="card-body">
        <div class="card-title">Знакомство с роботом</div>
        <div class="card-desc">Назовите имя — я запомню вас и буду узнавать</div>
      </div>
      <div class="card-arrow">
        <svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><polyline points="9 18 15 12 9 6"/></svg>
      </div>
    </a>

    <a class="card" href="photoservice.php">
      <div class="card-icon ic-amber">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
          <path d="M23 19a2 2 0 0 1-2 2H3a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h4l2-3h6l2 3h4a2 2 0 0 1 2 2z"/>
          <circle cx="12" cy="13" r="4"/>
        </svg>
      </div>
      <div class="card-body">
        <div class="card-title">Сделать фото</div>
        <div class="card-desc">Снимок на память с отправкой на электронную почту</div>
      </div>
      <div class="card-arrow">
        <svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><polyline points="9 18 15 12 9 6"/></svg>
      </div>
    </a>

    <a class="card" href="vignetteservice.php">
      <div class="card-icon ic-violet">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
          <rect x="3" y="3" width="18" height="18" rx="3"/>
          <circle cx="12" cy="10" r="3"/>
          <path d="M7 21v-1a5 5 0 0 1 10 0v1"/>
        </svg>
      </div>
      <div class="card-body">
        <div class="card-title">Фото-виньетки</div>
        <div class="card-desc">Открытки и тематические рамки института</div>
      </div>
      <div class="card-arrow">
        <svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><polyline points="9 18 15 12 9 6"/></svg>
      </div>
    </a>

    <a class="card" href="gallery.php">
      <div class="card-icon ic-sky">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
          <rect x="3" y="4" width="14" height="14" rx="2"/>
          <path d="M7 20h12a2 2 0 0 0 2-2V6"/>
          <circle cx="8.5" cy="9.5" r="1.5"/>
          <path d="M17 14l-3.5-3.5L7 17"/>
        </svg>
      </div>
      <div class="card-body">
        <div class="card-title">Фотогалерея</div>
        <div class="card-desc">Просмотр и отправка сделанных фото на почту</div>
      </div>
      <div class="card-arrow">
        <svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><polyline points="9 18 15 12 9 6"/></svg>
      </div>
    </a>

    <a class="card" href="video.php">
      <div class="card-icon ic-purple">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
          <rect x="2" y="4" width="20" height="16" rx="3"/>
          <polygon points="10 9 16 12 10 15 10 9" fill="currentColor"/>
        </svg>
      </div>
      <div class="card-body">
        <div class="card-title">Видеоролики</div>
        <div class="card-desc">Жизнь института, факультеты и мероприятия</div>
      </div>
      <div class="card-arrow">
        <svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><polyline points="9 18 15 12 9 6"/></svg>
      </div>
    </a>

    <a class="card" href="feedback.php">
      <div class="card-icon ic-teal">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
          <path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/>
          <path d="M9 10h6"/><path d="M12 7v6"/>
        </svg>
      </div>
      <div class="card-body">
        <div class="card-title">Видео-отзыв</div>
        <div class="card-desc">Запишите короткое пожелание или впечатление</div>
      </div>
      <div class="card-arrow">
        <svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><polyline points="9 18 15 12 9 6"/></svg>
      </div>
    </a>

    <a class="card" href="gadanie.php">
      <div class="card-icon ic-rose">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
          <path d="M12 3l2.2 4.8L19 10l-4.8 2.2L12 17l-2.2-4.8L5 10l4.8-2.2L12 3z"/>
          <path d="M19 16l1 2.2 2.2 1-2.2 1L19 22l-1-2.2-2.2-1 2.2-1L19 16z"/>
        </svg>
      </div>
      <div class="card-body">
        <div class="card-title">Гадание и карты</div>
        <div class="card-desc">Узнайте весёлое предсказание на учёбу и день</div>
      </div>
      <div class="card-arrow">
        <svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><polyline points="9 18 15 12 9 6"/></svg>
      </div>
    </a>

    <a class="card" href="games.php">
      <div class="card-icon ic-emerald">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
          <rect x="2" y="6" width="20" height="12" rx="4"/>
          <path d="M6 12h4"/><path d="M8 10v4"/>
          <circle cx="15.5" cy="11" r="1" fill="currentColor"/>
          <circle cx="17.5" cy="13" r="1" fill="currentColor"/>
        </svg>
      </div>
      <div class="card-body">
        <div class="card-title">Мини-игры</div>
        <div class="card-desc">Пазлы, цветные линии и напёрстки</div>
      </div>
      <div class="card-arrow">
        <svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><polyline points="9 18 15 12 9 6"/></svg>
      </div>
    </a>
  </main>

  <footer class="footer-bar">
    <span class="footer-label">Спросите Машу:</span>
    <span class="chip">«Как поступить без ЕГЭ?»</span>
    <span class="chip">«Какие есть факультеты?»</span>
    <span class="chip">«Где столовая и буфет?»</span>
    <span class="chip">«Сколько сейчас времени?»</span>
    <span class="chip">«Открой фотобудку!»</span>
  </footer>
</div>

<script src="dynrobot.js" charset="windows-1251"></script>
<script>
(function() {
  var months = ["января","февраля","марта","апреля","мая","июня","июля","августа","сентября","октября","ноября","декабря"];
  var days = ["воскресенье","понедельник","вторник","среда","четверг","пятница","суббота"];
  function pad2(n) { return n < 10 ? "0" + n : String(n); }
  function updateClock() {
    var d = new Date();
    var c = document.getElementById("kiosk-clock");
    var dt = document.getElementById("kiosk-date");
    if (c) { c.textContent = pad2(d.getHours()) + ":" + pad2(d.getMinutes()); }
    if (dt) { dt.textContent = d.getDate() + " " + months[d.getMonth()] + " " + d.getFullYear() + " · " + days[d.getDay()]; }
  }
  updateClock();
  setInterval(updateClock, 5000);
  try {
    if (window.SendToIScript) {
      SendToIScript("* UNLOCK HEAD");
      SendToIScript("* NOPRESENT");
    }
  } catch (e) {}
})();
</script>
</body>
</html>
