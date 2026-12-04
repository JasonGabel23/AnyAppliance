// Browser client for the Pi collector. One poll serves all subscribers on the page.
window.AnyApplianceData = (() => {
  const listeners = new Set();
  let polling = false;
  let lastSession, lastSequence, lastChange;

  async function getReadings() {
    const packet = await request('/api/readings');
    if (!Number.isInteger(packet.sequence) || !packet.readings || !packet.sensor_status) {
      throw new Error('Invalid sensor packet');
    }
    return packet;
  }

  function notify(packet, error) {
    for (const listener of listeners) {
      try {
        listener(packet, error);
      } catch (listenerError) {
        console.error('Sensor data listener failed', listenerError);
      }
    }
  }

  async function poll() {
    if (listeners.size === 0) {
      polling = false;
      return;
    }
    try {
      const packet = await getReadings();
      const now = performance.now();
      if (packet.session !== lastSession || packet.sequence !== lastSequence) {
        lastSession = packet.session;
        lastSequence = packet.sequence;
        lastChange = now;
      }
      if (now - lastChange > 5000) throw new Error('Collector stalled');
      notify(packet, null);
    } catch (error) {
      notify(null, error);
    }
    setTimeout(poll, 1000);
  }

  // Calls listener(packet, null) on success or listener(null, error) on failure.
  // Returns a function that detaches this subscription.
  function subscribe(listener) {
    if (typeof listener !== 'function') throw new TypeError('Expected a listener');
    const subscription = (packet, error) => listener(packet, error);
    listeners.add(subscription);
    if (!polling) {
      polling = true;
      lastSequence = undefined;
      poll();
    }
    return () => listeners.delete(subscription);
  }

  async function request(path, options = {}) {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 3000);
    try {
      const response = await fetch(path, {...options, cache: 'no-store', signal: controller.signal});
      if (!response.ok) throw new Error('Request failed (' + response.status + ')');
      return await response.json();
    } finally {
      clearTimeout(timer);
    }
  }

  async function setLabel(label) {
    const result = await request('/api/label', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({label}),
    });
    return result.label;
  }

  return Object.freeze({getReadings, subscribe, setLabel});
})();
