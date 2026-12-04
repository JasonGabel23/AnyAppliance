"use strict";

const $ = (selector) => document.querySelector(selector);

const main = $("main");
const heading = $("h1");
const subtitle = $("#page-subtitle");
const overview = [$(".overview-grid"), $(".bottom-grid")];
const dialog = $("#appliance-dialog");
const applianceButton = $("#open-selector");
const options = document.querySelectorAll(".appliance-option");
const navButtons = [...document.querySelectorAll(".nav-button")];

let selectedAppliance = "Washing Machine";
let currentPage = "overview";

// Local SVG illustrations: no image downloads needed.
const illustrations = {
  "Washing Machine": `
    <rect x="14" y="8" width="72" height="104" rx="14"/>
    <path d="M14 32H86M25 20H42"/>
    <circle cx="73" cy="20" r="2"/>
    <circle cx="50" cy="70" r="25"/>
    <circle cx="50" cy="70" r="18"/>
    <path d="M33 72C43 59 55 87 67 71"/>
  `,

  "Dryer": `
    <rect x="14" y="8" width="72" height="104" rx="14"/>
    <path d="M14 32H86M25 20H42"/>
    <circle cx="73" cy="20" r="3"/>
    <circle cx="50" cy="72" r="26"/>
    <path d="M38 60C30 67 46 74 38 83
             M50 60C42 67 58 74 50 83
             M62 60C54 67 70 74 62 83"/>
  `,

  "Dishwasher": `
    <rect x="12" y="8" width="76" height="104" rx="12"/>
    <path d="M12 32H88M35 23H65M23 88H77M23 96H77"/>
    <circle cx="75" cy="20" r="2"/>
    <path d="M28 80V55M39 80V51M50 80V55
             M61 80V51M72 80V55"/>
  `,

  "Refrigerator": `
    <rect x="21" y="5" width="58" height="110" rx="10"/>
    <path d="M21 46H79M31 21V34M31 60V82"/>
    <path d="M54 19V35M46 27H62
             M48 21L60 33M60 21L48 33"/>
  `
};

function iconFor(name) {
  return `
    <svg
      class="appliance-icon"
      viewBox="0 0 100 120"
      fill="none"
      stroke="currentColor"
      stroke-width="2"
      stroke-linecap="round"
      stroke-linejoin="round"
      aria-hidden="true"
    >
      ${illustrations[name]}
    </svg>
  `;
}

// Screens will display real values after the backend is connected.
const panels = {
  sensors: `
    <div class="sensor-list">
      ${[
        ["Temperature probe", "Surface temperature", "— °C"],
        ["Environment", "Ambient temperature · Humidity", "— °C / — %"],
        ["Vibration sensor", "RMS acceleration", "— m/s²"],
        ["USB microphone", "Relative RMS amplitude", "—"],
        ["Door contact", "Magnetic door sensor", "Unknown"]
      ].map(([name, detail, value]) => `
        <article class="sensor-row">
          <div>
            <h2>${name}</h2>
            <p>${detail}</p>
          </div>
          <strong>${value}</strong>
          <span class="health-label">No data</span>
        </article>
      `).join("")}
    </div>
  `,

  alerts: `
    <article class="empty-state">
      <span class="empty-symbol" aria-hidden="true">!</span>
      <h2>Waiting for monitoring data.</h2>
      <p>
        Connect the network Pi to receive sensor and appliance alerts.
      </p>
      <span class="health-label">Alert status unknown</span>
    </article>
  `,

  connection: `
    <div class="connection-grid">
      <article class="network-card">
        <span class="eyebrow">LOCAL NETWORK</span>
        <h2>Two Pis.<br>One clear view.</h2>
        <p>Network Pi → Display Pi</p>
        <small>
          Your teammate’s Pi collects readings.<br>
          This Pi displays them.
        </small>
      </article>

      <article class="connection-card">
        <h2>Connection details</h2>
        <dl>
          <div>
            <dt>Backend</dt>
            <dd>Not connected</dd>
          </div>
          <div>
            <dt>Data received</dt>
            <dd>None yet</dd>
          </div>
          <div>
            <dt>Viewport</dt>
            <dd id="viewport-size"></dd>
          </div>
          <div>
            <dt>Display mode</dt>
            <dd id="display-mode"></dd>
          </div>
        </dl>
        <p>The next stage connects your agreed JSON data format.</p>
      </article>
    </div>
  `
};

// Add the new screens to the existing HTML.
Object.entries(panels).forEach(([name, html]) => {
  const section = document.createElement("section");

  section.id = `page-${name}`;
  section.className = "view-panel";
  section.setAttribute("aria-label", name);
  section.hidden = true;
  section.innerHTML = html;

  main.append(section);
});

const titles = {
  overview: "A smarter view of everyday.",
  sensors: "Every signal, at a glance.",
  alerts: "Keep an eye on what matters.",
  connection: "Your appliance, connected."
};

// Subtle animation without animating continuously in the background.
function animateIn(element) {
  if (matchMedia("(prefers-reduced-motion: reduce)").matches) {
    return;
  }

  element.getAnimations().forEach((animation) => {
    animation.cancel();
  });

  element.animate(
    [
      { opacity: 0, transform: "translateY(8px)" },
      { opacity: 1, transform: "translateY(0)" }
    ],
    {
      duration: 240,
      easing: "ease-out"
    }
  );
}

function showPage(page) {
  currentPage = page;

  heading.textContent = titles[page];
  subtitle.textContent =
    `${selectedAppliance} · Appliance profile`;

  overview.forEach((section) => {
    section.hidden = page !== "overview";
  });

  document.querySelectorAll(".view-panel").forEach((section) => {
    section.hidden = section.id !== `page-${page}`;
  });

  navButtons.forEach((button) => {
    const active = button.dataset.page === page;

    button.classList.toggle("active", active);

    if (active) {
      button.setAttribute("aria-current", "page");
    } else {
      button.removeAttribute("aria-current");
    }
  });

  animateIn(main);
}

// Enable all four navigation buttons.
navButtons.forEach((button) => {
  button.disabled = false;
  button.dataset.page = button.textContent.trim().toLowerCase();

  button.addEventListener("click", () => {
    showPage(button.dataset.page);
  });
});

function updateAppliance() {
  $("#appliance-name").textContent = selectedAppliance;

  $(".appliance-main .appliance-icon").outerHTML =
    iconFor(selectedAppliance);

  applianceButton.setAttribute(
    "aria-label",
    `${selectedAppliance}. Select an appliance`
  );

  options.forEach((option) => {
    option.setAttribute(
      "aria-pressed",
      String(option.dataset.name === selectedAppliance)
    );
  });

  subtitle.textContent =
    `${selectedAppliance} · Appliance profile`;

  animateIn($(".appliance-main"));
}

// The live collector applies the browser choice only after the Pi accepts it.
window.applySelectedAppliance = (name) => {
  selectedAppliance = name;
  updateAppliance();
};

// Show matching illustrations inside the selector too.
options.forEach((option) => {
  const name = option.dataset.name;

  option.innerHTML = `
    ${iconFor(name)}
    <span>${name}</span>
    <span aria-hidden="true">↗</span>
  `;

  option.addEventListener("click", () => {
    if (window.ANYAPPLIANCE_LIVE === true) {
      window.dispatchEvent(new CustomEvent("appliance-selection-requested", {
        detail: {name}
      }));
      dialog.close();
      return;
    }
    selectedAppliance = name;
    updateAppliance();
    dialog.close();
  });
});

applianceButton.addEventListener("click", () => {
  dialog.showModal();
});

$("#close-selector").addEventListener("click", () => {
  dialog.close();
});

// Replace UI PREVIEW with a fullscreen button.
const fullscreenButton = document.createElement("button");

fullscreenButton.className = "fullscreen-button";
fullscreenButton.type = "button";

$(".mode-badge").replaceWith(fullscreenButton);

// A small message if the browser refuses fullscreen.
const notice = document.createElement("div");

notice.className = "toast";
notice.setAttribute("role", "status");
notice.hidden = true;

document.body.append(notice);

let noticeTimer;

fullscreenButton.addEventListener("click", async () => {
  try {
    if (document.fullscreenElement) {
      await document.exitFullscreen();
    } else {
      await document.documentElement.requestFullscreen();
    }
  } catch {
    notice.textContent =
      "Fullscreen unavailable. Try Chromium or use F11 with a keyboard.";

    notice.hidden = false;
    clearTimeout(noticeTimer);

    noticeTimer = setTimeout(() => {
      notice.hidden = true;
    }, 6000);
  }
});

function updateDisplay() {
  const full = Boolean(document.fullscreenElement);

  fullscreenButton.textContent =
    full ? "Exit fullscreen" : "Fullscreen";

  fullscreenButton.setAttribute("aria-pressed", String(full));

  $("#viewport-size").textContent =
    `${innerWidth} × ${innerHeight}`;

  $("#display-mode").textContent =
    full ? "Fullscreen" : "Browser window";
}

document.addEventListener("fullscreenchange", updateDisplay);
window.addEventListener("resize", updateDisplay);

updateAppliance();
updateDisplay();
showPage(currentPage);

// =====================================================
// DEMO DATA — simulated locally, no networking Pi needed
// =====================================================

// Added: keep the original demo available, but pause it in live mode.
if (window.ANYAPPLIANCE_LIVE !== true) {
(() => {
  let sequence = 0;
  let previousAppliance = "";
  let history = [];

  const metricValues = document.querySelectorAll(
    ".overview-grid .metric-value"
  );

  const sensorRows = document.querySelectorAll(
    "#page-sensors .sensor-row"
  );

  const chart = document.querySelector(".chart-placeholder");

  // Make the graph fit the existing card.
  chart.style.position = "relative";
  chart.style.display = "block";
  chart.style.minHeight = "30px";

  // Clearly identify these readings as simulated.
  $(".connection-label").textContent = "Demo · simulated data";

  $(".summary-card h2").textContent = "Demo readings are updating.";
  $(".summary-card p").textContent =
    "Values are generated locally every second. No physical sensors are connected.";

  $("#page-connection .network-card .eyebrow").textContent =
    "DEMO MODE";

  $("#page-connection .network-card h2").innerHTML =
    "Your dashboard.<br>Now with sample data.";

  $("#page-connection .network-card p").textContent =
    "Local simulation → Display";

  $("#page-connection .network-card small").textContent =
    "The networking Pi will replace this simulated data in the next stage.";

  $("#page-connection .connection-card > p").textContent =
    "Simulated readings update once per second.";

  $(".card-heading > span").textContent =
    "Last 60 seconds · simulated";

  function setMetric(element, value, unit) {
    element.replaceChildren(document.createTextNode(value));

    if (unit) {
      const unitLabel = document.createElement("span");
      unitLabel.textContent = ` ${unit}`;
      element.append(unitLabel);
    }
  }

  function createDemoPacket() {
    const t = Date.now() / 1000;

    // Gentle fluctuations make the demonstration easy to see.
    const surface = 29.4 + 0.6 * Math.sin(t / 9);
    const ambient = 23.8 + 0.3 * Math.sin(t / 13);
    const humidity = 48.2 + 1.5 * Math.sin(t / 11);
    const vibration = 0.32 + 0.08 * Math.sin(t * 1.7);
    const sound = 0.018 + 0.004 * Math.sin(t * 1.3);

    sequence += 1;

    // Same structure as the agreed backend JSON.
    return {
      device_id: "anyappliance_demo",
      appliance_name: selectedAppliance,
      timestamp: new Date().toISOString(),
      sequence: sequence,

      readings: {
        surface_temperature_c: surface,
        ambient_temperature_c: ambient,
        humidity_pct: humidity,
        vibration_rms_m_s2: vibration,
        sound_rms: sound,
        door_state: "closed"
      },

      sensor_status: {
        temperature_probe: "ok",
        environment: "ok",
        imu: "ok",
        microphone: "ok",
        door: "ok"
      },

      activity_state: "vibration_detected",
      alerts: []
    };
  }

  function drawTrend(now) {
    // Keep only readings generated during the last minute.
    history = history.filter((point) => now - point.time <= 60000);

    const points = history.map((point) => {
      // Newest reading appears at the right-hand edge.
      const x = 8 + (1 - (now - point.time) / 60000) * 584;

      // Fixed display range: 0 to 0.6 m/s².
      const normalized = Math.min(1, Math.max(0, point.value / 0.6));
      const y = 72 - normalized * 64;

      return `${x.toFixed(1)},${y.toFixed(1)}`;
    });

    const lastPoint = points[points.length - 1].split(",");

    chart.innerHTML = `
      <svg
        viewBox="0 0 600 80"
        preserveAspectRatio="none"
        role="img"
        aria-label="Simulated vibration readings over the last minute"
        style="position:absolute;inset:0;width:100%;height:100%;"
      >
        <path
          d="M8 20H592 M8 40H592 M8 60H592"
          fill="none"
          stroke="#e4e4e8"
          stroke-width="1"
        />

        <polyline
          points="${points.join(" ")}"
          fill="none"
          stroke="#53535e"
          stroke-width="2"
          stroke-linecap="round"
          stroke-linejoin="round"
          vector-effect="non-scaling-stroke"
        />

        <circle
          cx="${lastPoint[0]}"
          cy="${lastPoint[1]}"
          r="3"
          fill="#53535e"
        />
      </svg>
    `;
  }

  function updateDemo() {
    // Start a fresh graph when another appliance is selected.
    if (previousAppliance !== selectedAppliance) {
      history = [];
      previousAppliance = selectedAppliance;
    }

    const packet = createDemoPacket();
    const r = packet.readings;
    const now = Date.now();

    // Overview measurements.
    setMetric(
      metricValues[0],
      r.surface_temperature_c.toFixed(1),
      "°C"
    );

    setMetric(
      metricValues[1],
      r.humidity_pct.toFixed(1),
      "%"
    );

    setMetric(
      metricValues[2],
      r.vibration_rms_m_s2.toFixed(2),
      "m/s²"
    );

    setMetric(
      metricValues[3],
      r.sound_rms.toFixed(3),
      ""
    );

    $(".appliance-status").textContent =
      "Vibration detected · demo";

    // Detailed Sensors screen.
    const sensorValues = [
      `${r.surface_temperature_c.toFixed(1)} °C`,
      `${r.ambient_temperature_c.toFixed(1)} °C / ${r.humidity_pct.toFixed(1)} %`,
      `${r.vibration_rms_m_s2.toFixed(2)} m/s²`,
      `${r.sound_rms.toFixed(3)} RMS`,
      "Closed"
    ];

    sensorRows.forEach((row, index) => {
      row.querySelector("strong").textContent = sensorValues[index];
      row.querySelector(".health-label").textContent = "OK · demo";
    });

    // Alerts screen: this demo packet has no alerts.
    $("#page-alerts .empty-symbol").textContent = "✓";
    $("#page-alerts h2").textContent = "No alerts in this demo.";
    $("#page-alerts p").textContent =
      "All five simulated sensors are reporting normally.";
    $("#page-alerts .health-label").textContent =
      "Simulated data";

    // Connection screen.
    const connectionValues = document.querySelectorAll(
      "#page-connection .connection-card dd"
    );

    connectionValues[0].textContent = "Not connected · demo";

    connectionValues[1].textContent =
      `#${packet.sequence} · ${new Date(packet.timestamp).toLocaleTimeString()}`;

    // Add one real-time demo sample to the chart.
    history.push({
      time: now,
      value: r.vibration_rms_m_s2
    });

    drawTrend(now);
  }

  // Display values immediately, then update every second.
  updateDemo();
  setInterval(updateDemo, 1000);
})();

} // End live-mode guard
