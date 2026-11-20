// Real sensor data. Only Hardware/run.py acquires sensors and writes CSV.
(() => {
  if (window.ANYAPPLIANCE_LIVE !== true) return;
  document.documentElement.classList.add("live-mode");
  const metrics = [...document.querySelectorAll('.overview-grid .metric-value')];
  const rows = [...document.querySelectorAll('#page-sensors .sensor-row')];
  const connection = [...document.querySelectorAll('#page-connection .connection-card dd')];
  const chart = $('.chart-placeholder');
  let history = [], lastSequence = null;
  const fmt = (v, n=2) => Number.isFinite(v) ? v.toFixed(n) : '—';
  applianceButton.disabled = true; // This collector is attached to one washer.
  applianceButton.querySelector('.appliance-footer').textContent = 'Washing machine · live sensors';
  $('.summary-note').textContent = 'Live measurements · automatic classification pending';
  $('#page-connection .network-card h2').textContent = 'Live washer readings';
  $('#page-connection .network-card p').textContent = 'Sensors → Pi collector → Dashboard';
  $('#page-connection .network-card small').textContent = 'Collection and CSV logging continue while the backend runs, even with the browser closed.';
  $('#page-connection .connection-card > p').textContent = 'Live updates approximately once per second.';
  chart.style.cssText = 'position:relative;display:block;min-height:60px;';

  const controls = document.createElement('section');
  controls.className = 'capture-controls';
  controls.innerHTML = `<strong>Label the observed washer stage</strong>
    <p>These buttons annotate the CSV. They are not AI predictions.</p>
    <div class="stage-buttons"></div><p id="capture-label">Current label: unlabeled</p>
    <small id="capture-session"></small>`;
  main.append(controls);
  const labels = ['unlabeled','idle','fill','wash','rinse','drain','spin','finished'];
  for (const label of labels) {
    const button = document.createElement('button');
    button.textContent = label;
    button.dataset.label = label;
    button.addEventListener('click', async () => {
      try {
        const response = await fetch('/api/label', {method:'POST',
          headers:{'Content-Type':'application/json'},body:JSON.stringify({label}),
          signal:AbortSignal.timeout(3000)});
        if (!response.ok) throw new Error('Could not save label');
        $('#capture-label').textContent = `Label saved: ${label}`;
      } catch (err) { $('#capture-label').textContent = 'Label not saved: backend unavailable'; }
    });
    controls.querySelector('.stage-buttons').append(button);
  }

  function trend() {
    const now = Date.now();
    history = history.filter(p => now-p.time <= 60000);
    if (!history.length) { chart.textContent='Waiting for vibration readings'; return; }
    const ceiling = Math.max(.1, ...history.map(p=>p.value))*1.2;
    const points = history.map(p=>`${(8+(1-(now-p.time)/60000)*584).toFixed(1)},${(72-p.value/ceiling*64).toFixed(1)}`).join(' ');
    $('.card-heading > span').textContent=`Last 60 seconds · scale 0–${ceiling.toFixed(2)} m/s²`;
    chart.innerHTML=`<svg viewBox="0 0 600 80" preserveAspectRatio="none" role="img" aria-label="Live vibration trend" style="position:absolute;inset:0;width:100%;height:100%"><path d="M8 20H592 M8 40H592 M8 60H592" fill="none" stroke="#ddd"/><polyline points="${points}" fill="none" stroke="#53535e" stroke-width="2" vector-effect="non-scaling-stroke"/></svg>`;
  }

  function offline() {
    $('.connection-label').textContent='Disconnected · no fresh readings';
    metrics.forEach(e=>{e.textContent='—';});
    rows.forEach(row=>{row.querySelector('strong').textContent='—';row.querySelector('.health-label').textContent='Unavailable';});
    $('.appliance-status').textContent='No live connection';
    $('.summary-card h2').textContent='Waiting for the collector';
    $('.summary-card p').textContent='Start Hardware/run.py on the Pi. Readings are not simulated.';
    connection[0].textContent='Disconnected';
    $('#page-alerts h2').textContent='Live status unavailable';
    $('#page-alerts p').textContent='The backend is not supplying fresh readings.';
    $('#page-alerts .health-label').textContent='Disconnected';
    history=[]; trend();
  }

  function render(p) {
    const r=p.readings, health=p.sensor_status;
    $('.connection-label').textContent='Connected · live sensor data';
    metrics[0].textContent=fmt(r.surface_temperature_c,1)+' °C';
    metrics[1].textContent=fmt(r.humidity_pct,1)+' %';
    metrics[2].textContent=fmt(r.vibration_rms_m_s2,3)+' m/s²';
    metrics[3].textContent=fmt(r.sound_rms,4);
    const values=[fmt(r.surface_temperature_c,1)+' °C',
      fmt(r.ambient_temperature_c,1)+' °C / '+fmt(r.humidity_pct,1)+' %',
      fmt(r.vibration_rms_m_s2,3)+' m/s²', fmt(r.sound_rms,4)+' RMS', 'Not connected'];
    const keys=['temperature_probe','environment','imu','microphone','door'];
    rows.forEach((row,i)=>{
      row.querySelector('strong').textContent=values[i];
      row.querySelector('.health-label').textContent=health[keys[i]].replaceAll('_',' ');
    });
    $('.appliance-status').textContent='Collecting · stage labeled manually';
    $('.summary-card h2').textContent=p.alerts.length?'Check sensor status':'Sensor readings are updating';
    $('.summary-card p').textContent=p.alerts.length?p.alerts.join(' | '):'Temperature, humidity, vibration and sound are being logged. Door and current sensing are not connected.';
    $('#page-alerts h2').textContent=p.alerts.length?'Sensor attention needed':'No sensor read errors';
    $('#page-alerts p').textContent=p.alerts.length?p.alerts.join(' | '):'Appliance fault detection is not enabled. Door and current are not monitored.';
    $('#page-alerts .health-label').textContent='Hardware status only';
    connection[0].textContent='Connected';
    connection[1].textContent=`#${p.sequence} · ${new Date(p.timestamp).toLocaleTimeString()}`;
    $('#capture-label').textContent=`Current label: ${p.manual_label} · manual observation`;
    $('#capture-session').textContent=`Saving: DataSets/${p.session}/readings.csv`;
    controls.querySelectorAll('button').forEach(b=>{
      b.setAttribute('aria-pressed',String(b.dataset.label===p.manual_label));
    });
    if (p.sequence!==lastSequence) {
      if (Number.isFinite(r.vibration_rms_m_s2)) history.push({time:Date.now(),value:r.vibration_rms_m_s2});
      else history=[];
      lastSequence=p.sequence;
    }
    trend();
  }

  let lastChanged=0, sequence=null;
  async function poll() {
    try {
      const response=await fetch('/api/readings',{cache:'no-store',signal:AbortSignal.timeout(3000)});
      if (!response.ok) throw new Error('Backend unavailable');
      const p=await response.json();
      if (sequence!==p.sequence) {sequence=p.sequence;lastChanged=Date.now();}
      if (Date.now()-lastChanged>5000) throw new Error('Collector stalled');
      render(p);
    } catch(err) {offline();}
    setTimeout(poll,1000);
  }
  offline(); poll();
})();
