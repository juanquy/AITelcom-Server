  // Intl date formatter using profile locale/timezone if available
  let USER_LOCALE = 'en-US';
  let USER_TZ = 'UTC';
  async function loadProfileLocale() {
    try {
      const r = await fetch('/me/profile');
      if (!r.ok) return;
      const j = await r.json();
      USER_LOCALE = (j.profile && j.profile.locale) || USER_LOCALE;
      USER_TZ = (j.profile && j.profile.timezone) || USER_TZ;
    } catch { }
  }
  function dtf() { try { return new Intl.DateTimeFormat(USER_LOCALE || 'en-US', { timeZone: USER_TZ || 'UTC', hour: '2-digit', minute: '2-digit', month: 'short', day: '2-digit' }); } catch { return new Intl.DateTimeFormat('en-US', { hour: '2-digit', minute: '2-digit' }); } }

  // Zabbix Charts
  window.loadZabbix = async () => {
    console.log('loadZabbix called');
    if (typeof echarts === 'undefined') {
      console.error('Echarts library not loaded!');
      alert('Echarts library not loaded');
      return;
    }

    const ids = document.getElementById('z_items').value;
    if (!ids) {
      console.warn('No Item IDs entered');
      return;
    }
    try {
      console.log('Fetching Zabbix history for IDs:', ids);
      const r = await fetch(`/api/zabbix/history?item_ids=${ids}&limit=100`);
      if (!r.ok) throw new Error('Failed to fetch');
      const j = await r.json();
      console.log('Zabbix Response:', j);

      const el = document.getElementById('c_zabbix');
      // Ensure height is set
      el.style.minHeight = '300px';

      let chart;
      try {
        chart = echarts.init(el, 'dark');
      } catch (initErr) {
        console.error('Echarts init failed:', initErr);
        throw initErr;
      }

      // Group by itemid
      const series = {};
      (j.history || []).forEach(pt => {
        if (!series[pt.itemid]) series[pt.itemid] = [];
        series[pt.itemid].push([parseInt(pt.clock) * 1000, parseFloat(pt.value)]);
      });

      console.log('Parsed Series Data:', series);

      if (Object.keys(series).length === 0) {
        console.warn('No data points found in history');
        alert('No data found for these items');
      }

      const seriesList = Object.keys(series).map(k => ({
        name: `Item ${k}`,
        type: 'line',
        data: series[k].sort((a, b) => a[0] - b[0]),
        showSymbol: true,
        symbolSize: 8
      }));

      const option = {
        backgroundColor: 'transparent',
        tooltip: { trigger: 'axis' },
        xAxis: { type: 'time', splitLine: { show: false } },
        yAxis: { type: 'value', splitLine: { lineStyle: { color: 'rgba(255,255,255,0.1)' } } },
        grid: { top: 30, bottom: 30, left: 40, right: 20 },
        series: seriesList
      };

      console.log('Echarts Option:', option);
      chart.setOption(option);
      console.log('Chart option set');
    } catch (e) { console.error(e); alert('Error loading Zabbix data: ' + e.message); }
  };

  async function loadTraffic() {
    const r = await fetch('/charts/traffic?window_minutes=60');
    const j = await r.json();
    const el = document.getElementById('c_traffic');
    const chart = echarts.init(el, 'dark');
    chart.setOption({
      backgroundColor: 'transparent',
      xAxis: { type: 'time', splitLine: { show: false } },
      yAxis: { type: 'value', name: 'bps', splitLine: { lineStyle: { color: 'rgba(255,255,255,0.1)' } } },
      grid: { top: 30, bottom: 30, left: 50, right: 20 },
      tooltip: { trigger: 'axis', formatter: (p) => { if (!p || !p.length) return ''; const d = new Date(p[0].value[0]); return dtf().format(d) + '<br/>' + p.map(i => `${i.seriesName || 'agg'}: ${Math.round(i.value[1])}`).join('<br/>'); } },
      series: j.series.map(s => ({ name: s.name, type: 'line', smooth: true, showSymbol: false, data: s.data, areaStyle: { opacity: 0.2 } }))
    });
  }
  async function loadAlarms() {
    const r = await fetch('/charts/alarms?window_minutes=60');
    const j = await r.json();
    const el = document.getElementById('c_alarms');
    const chart = echarts.init(el, 'dark');
    const cats = Object.keys(j.bars || {});
    const vals = Object.values(j.bars || {});
    chart.setOption({
      backgroundColor: 'transparent',
      xAxis: { type: 'category', data: cats },
      try {
        const ws = new WebSocket((location.protocol === 'https:' ? 'wss://' : 'ws://') + location.host + '/ws/chat');
        const siteCtx = (new URLSearchParams(location.search)).get('site') || '';
        ws.onopen = () => ws.send(JSON.stringify({ input: i.value, site: siteCtx }));
        ws.onmessage = (ev) => {
          try {
            const j = JSON.parse(ev.data);
            if (j.delta) reply.textContent += j.delta;
            if (j.approval_required) {
              showApproval(j);
            }
            if (j.event) appendTimeline(j);
            if (j.done) ws.close();
            if (j.error) { reply.textContent = 'Error: ' + j.error; ws.close(); }
          } catch { reply.textContent += ev.data; }
        };
        ws.onerror = async () => {
          const r = await fetch('/chat', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ input: i.value }) });
          const j = await r.json();
          reply.textContent = j.reply || JSON.stringify(j);
        };
      } catch {
        const r = await fetch('/chat', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ input: i.value }) });
        const j = await r.json();
        reply.textContent = j.reply || JSON.stringify(j);
      }
    } else {
      const r = await fetch('/chat', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ input: i.value }) });
      const j = await r.json();
      reply.textContent = j.reply || JSON.stringify(j);
    }
    i.value = '';
  }
  function showApproval(ev) {
    const cont = document.getElementById('toasts');
    const div = document.createElement('div');
    div.className = 'toast err';
    const plan = ev.params && ev.params.plan ? `<div style=\"margin-top:6px; font-size:12px;\"><b>Plan:</b> ${escapeHtml(String(ev.params.plan)).slice(0, 500)}${(String(ev.params.plan).length > 500) ? '…' : ''}</div>` : '';
    div.innerHTML = `Approval required for <b>${ev.tool}</b><br/><small>id=${ev.action_id}</small>${plan}<br/><div style="margin-top:6px;"><button id="appr_yes">Approve</button> <button id="appr_no">Deny</button></div>`;
    cont.appendChild(div);
    div.querySelector('#appr_yes').onclick = async () => { await fetch('/actions/approve', { method: 'POST', body: new URLSearchParams({ action_id: String(ev.action_id), approve: '1' }) }); div.remove(); };
    div.querySelector('#appr_no').onclick = async () => { await fetch('/actions/approve', { method: 'POST', body: new URLSearchParams({ action_id: String(ev.action_id), approve: '0' }) }); div.remove(); };
  }
  function appendTimeline(ev) {
    const el = document.getElementById('timeline');
    if (ev.event === 'tool_call') {
      el.textContent += `\n> tool_call ${ev.name}(${JSON.stringify(ev.params)})`;
    } else if (ev.event === 'tool_result') {
      el.textContent += `\n< tool_result ${ev.name || ''}: ${JSON.stringify(ev.result)}`;
    } else if (ev.event === 'approval_required') {
      el.textContent += `\n! approval_required ${ev.tool} id=${ev.action_id}`;
    }
  }
  // Pending actions panel
  (function actionsLoop() {
    const el = document.getElementById('actions');
    const toolbar = document.getElementById('actions_toolbar');
    const toasts = document.getElementById('toasts');
    let filter = localStorage.getItem('actions_filter') || 'pending';
    function setActive() { toolbar.querySelectorAll('.af').forEach(b => { b.style.opacity = (b.dataset.status === filter) ? '1' : '0.6'; }); }
    toolbar.querySelectorAll('.af').forEach(b => b.onclick = () => { filter = b.dataset.status; localStorage.setItem('actions_filter', filter); setActive(); step(true); });
    setActive();
    // WS for action updates
    try {
      const s = new WebSocket((location.protocol === 'https:' ? 'wss://' : 'ws://') + location.host + '/ws/actions');
      s.onmessage = (ev) => { try { const j = JSON.parse(ev.data); if (j.event === 'action_update') { step(true); const a = j.action || {}; const t = document.createElement('div'); t.className = 'toast ' + (a.status === 'executed' ? 'ok' : 'err'); t.textContent = `Action ${a.id} ${a.status}`; toasts.appendChild(t); setTimeout(() => { t.style.opacity = '0'; t.style.transition = 'opacity .4s'; setTimeout(() => t.remove(), 400); }, 5000); } } catch { } };
    } catch { }
    async function step(immediate) {
      try {
        const qs = filter && filter !== 'all' ? `&status=${encodeURIComponent(filter)}` : '';
        const r = await fetch('/actions/pending?limit=100' + qs);
        const j = await r.json();
        const items = j.items || [];
        if (!items.length) { el.innerHTML = '<div>No actions.</div>'; return setTimeout(step, 15000); }
        let html = '<table style="width:100%; border-collapse:collapse;">';
        html += '<thead><tr><th style="text-align:left; padding:4px; border-bottom:1px solid rgba(255,255,255,0.1);">ID</th><th style="text-align:left;padding:4px; border-bottom:1px solid rgba(255,255,255,0.1);">Time</th><th style="text-align:left;padding:4px; border-bottom:1px solid rgba(255,255,255,0.1);">Tool</th><th style="text-align:left;padding:4px; border-bottom:1px solid rgba(255,255,255,0.1);">Status</th><th style="text-align:left;padding:4px; border-bottom:1px solid rgba(255,255,255,0.1);">Actions</th></tr></thead><tbody>';
        items.forEach(it => {
          const dt = new Date(it.ts);
          const time = dt.toLocaleString();
          const rowId = `act_${it.id}`;
          html += `<tr><td style=\"padding:4px; border-bottom:1px solid rgba(255,255,255,0.05);\">${it.id}</td><td style=\"padding:4px; border-bottom:1px solid rgba(255,255,255,0.05);\">${time}</td><td style=\"padding:4px; border-bottom:1px solid rgba(255,255,255,0.05);\">${it.tool}</td><td style=\"padding:4px; border-bottom:1px solid rgba(255,255,255,0.05);\">${it.status}</td><td style=\"padding:4px; border-bottom:1px solid rgba(255,255,255,0.05);\">${renderRowActions(it)} <button onclick=\"toggleDetails('${rowId}')\" class="secondary" style="padding:4px 8px; font-size:0.8rem;">Details</button></td></tr>`;
          html += `<tr id="${rowId}" style="display:none;"><td colspan="5" style="padding:6px 8px; background:rgba(0,0,0,0.2);"><div><b>Params:</b><pre style="white-space:pre-wrap;">${escapeHtml(JSON.stringify(it.params, null, 2))}</pre></div>${it.result ? `<div><b>Result:</b><pre style=\"white-space:pre-wrap;\">${escapeHtml(JSON.stringify(it.result, null, 2))}</pre></div>` : ''}</td></tr>`;
        });
        html += '</tbody></table>';
        el.innerHTML = html;
      } catch (e) {
        el.textContent = 'Actions unavailable';
      } finally {
        setTimeout(step, 15000);
      }
    }
    function renderRowActions(it) {
      if (it.status === 'pending') {
        return `<button onclick=\"approve(${it.id},1)\" style="padding:4px 8px; font-size:0.8rem;">Approve</button> <button onclick=\"approve(${it.id},0)\" class="secondary" style="padding:4px 8px; font-size:0.8rem;">Deny</button>`;
      }
      return '';
    }
    window.toggleDetails = function (id) { const tr = document.getElementById(id); if (tr) tr.style.display = (tr.style.display === 'none' || !tr.style.display) ? 'table-row' : 'none'; };
    window.escapeHtml = function (s) { return (s || '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', '\'': '&#39;' }[c])); };
    window.approve = async function (id, yes) { try { const r = await fetch('/actions/approve', { method: 'POST', body: new URLSearchParams({ action_id: String(id), approve: String(yes) }) }); if (r.ok) { const j = await r.json(); const toast = document.createElement('div'); toast.className = 'toast ' + (j.status === 'executed' ? 'ok' : 'err'); toast.textContent = `Action ${id} ${j.status}`; toasts.appendChild(toast); setTimeout(() => { toast.style.opacity = '0'; toast.style.transition = 'opacity .4s'; setTimeout(() => toast.remove(), 400); }, 5000); } } catch (e) { } };
    step(true);
  })();
  // Mic (MediaRecorder -> /stt)
  {
    const btn = document.getElementById('mic');
    let recording = false;
    let mediaRecorder; let chunks = [];
    btn.onclick = async (e) => {
      e.preventDefault();
      if (!recording) {
        try {
          const sel = localStorage.getItem('pref_mic_id');
          const constraints = sel ? { audio: { deviceId: { exact: sel } } } : { audio: true };
          const stream = await navigator.mediaDevices.getUserMedia(constraints);
          chunks = [];
          mediaRecorder = new MediaRecorder(stream, { mimeType: 'audio/webm' });
          mediaRecorder.ondataavailable = (ev) => { if (ev.data.size > 0) chunks.push(ev.data); };
          mediaRecorder.onstop = async () => {
            const blob = new Blob(chunks, { type: 'audio/webm' });
            const fd = new FormData(); fd.append('audio', blob, 'audio.webm');
            try {
              const r = await fetch('/stt', { method: 'POST', body: fd });
              const j = await r.json();
              const text = j.text || j.transcript || '';
              if (text) { document.getElementById('msg').value = text; }
            } catch (e) { console.error(e); }
          };
          mediaRecorder.start(); recording = true; btn.textContent = '⏹️';
        } catch (err) { console.error(err); }
      } else {
        mediaRecorder && mediaRecorder.stop(); recording = false; btn.textContent = '🎙️';
      }
    };
  }
  // TTS Speak
  {
    const btn = document.getElementById('speak');
    btn.onclick = async (e) => {
      e.preventDefault();
      const text = document.getElementById('reply').textContent || '';
      if (!text) return;
      const useBrowser = localStorage.getItem('pref_browser_tts') === '1';
      if (useBrowser && 'speechSynthesis' in window) {
        const ut = new SpeechSynthesisUtterance(text);
        speechSynthesis.speak(ut);
        return;
      }
      const useTts = localStorage.getItem('pref_tts') !== '0';
      if (!useTts) return;
      try {
        const r = await fetch('/tts', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ text }) });
        if (!r.ok) return;
        const blob = await r.blob();
        const url = URL.createObjectURL(blob);
        const audio = new Audio(url);
        const spk = localStorage.getItem('pref_speaker_id');
        if (spk && typeof audio.setSinkId === 'function') { try { await audio.setSinkId(spk); } catch (e) { } }
        audio.play();
      } catch (e) { console.error(e); }
    };
  }
  // Prefs init
  (function initPrefs() {
    const qs = id => document.getElementById(id);
    const get = (k, d) => localStorage.getItem(k) ?? d;
    // Load server-side preferences (if available), then fall back to localStorage
    try {
      fetch('/me/preferences').then(r => r.ok ? r.json() : null).then(j => {
        const sp = (j && j.prefs) || {};
        const getp = (k, d) => (sp[k] !== undefined ? (sp[k] ? '1' : '0') : (localStorage.getItem(k) ?? d));
        qs('p_stream').checked = getp('pref_streaming', '1') === '1';
        qs('p_tts').checked = getp('pref_tts', '1') === '1';
        qs('p_btts').checked = getp('pref_browser_tts', '0') === '1';
        qs('p_mute').checked = getp('pref_mute_alerts', '0') === '1';
        qs('p_ndb').checked = getp('pref_notify_db', '1') === '1';
        qs('p_nstt').checked = getp('pref_notify_stt', '1') === '1';
        qs('p_ntts').checked = getp('pref_notify_tts', '1') === '1';
        qs('p_nflow').checked = getp('pref_notify_flow', '1') === '1';
      }).catch(() => { });
    } catch { }
    // Initialize from localStorage immediately to avoid flicker
    qs('p_stream').checked = (localStorage.getItem('pref_streaming') ?? '1') === '1';
    qs('p_tts').checked = (localStorage.getItem('pref_tts') ?? '1') === '1';
    qs('p_btts').checked = (localStorage.getItem('pref_browser_tts') ?? '0') === '1';
    function savePref(key, val) {
      localStorage.setItem(key, val ? '1' : '0');
      fetch('/me/preferences', { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ [key]: val }) }).catch(() => { });
    }
    qs('p_stream').onchange = e => savePref('pref_streaming', e.target.checked);
    qs('p_tts').onchange = e => savePref('pref_tts', e.target.checked);
    qs('p_btts').onchange = e => savePref('pref_browser_tts', e.target.checked);
    // Alerts prefs
    const setPref = (key, elid) => qs(elid).onchange = e => localStorage.setItem(key, e.target.checked ? '1' : '0');
    // Initialize alert prefs
    qs('p_mute').checked = get('pref_mute_alerts', '0') === '1';
    qs('p_ndb').checked = get('pref_notify_db', '1') === '1';
    qs('p_nstt').checked = get('pref_notify_stt', '1') === '1';
    qs('p_ntts').checked = get('pref_notify_tts', '1') === '1';
    qs('p_nflow').checked = get('pref_notify_flow', '1') === '1';
    setPref('pref_mute_alerts', 'p_mute');
    setPref('pref_notify_db', 'p_ndb');
    setPref('pref_notify_stt', 'p_nstt');
    setPref('pref_notify_tts', 'p_ntts');
    setPref('pref_notify_flow', 'p_nflow');
    // Override setPref to save to server too
    function setPref(key, elid) {
      const el = qs(elid);
      el.onchange = e => savePref(key, e.target.checked);
    }
    // Enumerate devices
    async function refreshDevices() {
      try {
        const devices = await navigator.mediaDevices.enumerateDevices();
        const micSel = qs('mic_dev'); const spkSel = qs('spk_dev');
        micSel.innerHTML = ''; spkSel.innerHTML = '';
        const micPref = localStorage.getItem('pref_mic_id') || '';
        const spkPref = localStorage.getItem('pref_speaker_id') || '';
        devices.filter(d => d.kind === 'audioinput').forEach(d => {
          const opt = document.createElement('option'); opt.value = d.deviceId; opt.textContent = d.label || ('mic ' + (micSel.length + 1)); micSel.appendChild(opt);
        });
        devices.filter(d => d.kind === 'audiooutput').forEach(d => {
          const opt = document.createElement('option'); opt.value = d.deviceId; opt.textContent = d.label || ('spk ' + (spkSel.length + 1)); spkSel.appendChild(opt);
        });
        if (micPref) micSel.value = micPref;
        if (spkPref) spkSel.value = spkPref;
        micSel.onchange = e => localStorage.setItem('pref_mic_id', e.target.value);
        spkSel.onchange = e => localStorage.setItem('pref_speaker_id', e.target.value);
      } catch (e) { /* may require permission */ }
    }
    if (navigator.mediaDevices && navigator.mediaDevices.enumerateDevices) refreshDevices();
    // Test TTS button
    const tbtn = document.getElementById('tts_test');
    tbtn.onclick = async (e) => {
      e.preventDefault();
      const text = (document.getElementById('tts_text').value || '').trim();
      if (!text) return;
      const useBrowser = localStorage.getItem('pref_browser_tts') === '1';
      if (useBrowser && 'speechSynthesis' in window) { const ut = new SpeechSynthesisUtterance(text); speechSynthesis.speak(ut); return; }
      const useTts = localStorage.getItem('pref_tts') !== '0';
      if (!useTts) return;
      try {
        const r = await fetch('/tts', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ text }) });
        if (!r.ok) return;
        const blob = await r.blob(); const url = URL.createObjectURL(blob);
        const audio = new Audio(url); const spk = localStorage.getItem('pref_speaker_id');
        if (spk && typeof audio.setSinkId === 'function') { try { await audio.setSinkId(spk); } catch (e) { } }
        audio.play();
      } catch (e) { console.error(e); }
    };
  })();
  loadTraffic();
  loadAlarms();
  (async () => {
    await loadProfileLocale();
    const r = await fetch('/charts/latency?window_minutes=60');
    const j = await r.json();
    const el = document.getElementById('c_latency');
    const chart = echarts.init(el, 'dark');
    chart.setOption({ backgroundColor: 'transparent', xAxis: { type: 'time', axisLabel: { formatter: (val) => dtf().format(new Date(val)) }, splitLine: { show: false } }, yAxis: { type: 'value', name: 'ms', splitLine: { lineStyle: { color: 'rgba(255,255,255,0.1)' } } }, grid: { top: 30, bottom: 30, left: 40, right: 20 }, tooltip: { trigger: 'axis', formatter: (p) => { if (!p || !p.length) return ''; const d = new Date(p[0].value[0]); return dtf().format(d) + '<br/>' + p.map(i => `${i.seriesName}: ${Math.round(i.value[1])} ms`).join('<br/>'); } }, series: j.series.map(s => ({ name: s.name, type: 'line', smooth: true, showSymbol: false, data: s.data })) });
  })();
  (async () => {
    const r = await fetch('/charts/interfaces/top?window_minutes=60&limit=10');
    const j = await r.json();
    const el = document.getElementById('c_topif');
    const chart = echarts.init(el, 'dark');
    const cats = (j.rows || []).map(x => x.iface);
    const vals = (j.rows || []).map(x => x.avg_bps);
    chart.setOption({ backgroundColor: 'transparent', xAxis: { type: 'category', data: cats }, yAxis: { type: 'value', name: 'bps', splitLine: { lineStyle: { color: 'rgba(255,255,255,0.1)' } } }, grid: { top: 30, bottom: 30, left: 50, right: 20 }, series: [{ type: 'bar', data: vals, itemStyle: { borderRadius: [4, 4, 0, 0] } }] });
  })();
  (async () => {
    const r = await fetch('/charts/interfaces/errors_discards?window_minutes=60&limit=10');
    const j = await r.json();
    const el = document.getElementById('c_errdisc');
    const chart = echarts.init(el, 'dark');
    const cats = (j.rows || []).map(x => x.iface);
    const vals = (j.rows || []).map(x => x.err_disc);
    chart.setOption({ backgroundColor: 'transparent', xAxis: { type: 'category', data: cats }, yAxis: { type: 'value', splitLine: { lineStyle: { color: 'rgba(255,255,255,0.1)' } } }, grid: { top: 30, bottom: 30, left: 40, right: 20 }, series: [{ type: 'bar', data: vals, itemStyle: { borderRadius: [4, 4, 0, 0] } }] });
  })();
  (async () => {
    const r = await fetch('/charts/availability?window_minutes=60');
    const j = await r.json();
    const el = document.getElementById('c_avail');
    const chart = echarts.init(el, 'dark');
    const cats = (j.rows || []).map(x => x.target);
    const vals = (j.rows || []).map(x => x.up_pct);
    chart.setOption({ backgroundColor: 'transparent', xAxis: { type: 'category', data: cats }, yAxis: { type: 'value', name: '% up', min: 0, max: 100, splitLine: { lineStyle: { color: 'rgba(255,255,255,0.1)' } } }, grid: { top: 30, bottom: 30, left: 40, right: 20 }, series: [{ type: 'bar', data: vals, itemStyle: { borderRadius: [4, 4, 0, 0] } }] });
  })();
  (async () => {
    const r = await fetch('/charts/bgp/sessions?window_minutes=60');
    const j = await r.json();
    const el = document.getElementById('c_bgp');
    const chart = echarts.init(el, 'dark');
    const cats = (j.rows || []).map(x => x.device);
    const up = (j.rows || []).map(x => x.up);
    const down = (j.rows || []).map(x => x.down);
    chart.setOption({ backgroundColor: 'transparent', xAxis: { type: 'category', data: cats }, yAxis: { type: 'value', splitLine: { lineStyle: { color: 'rgba(255,255,255,0.1)' } } }, grid: { top: 30, bottom: 30, left: 40, right: 20 }, legend: { textStyle: { color: '#ccc' } }, series: [{ name: 'up', type: 'bar', data: up, itemStyle: { borderRadius: [4, 4, 0, 0] } }, { name: 'down', type: 'bar', data: down, itemStyle: { borderRadius: [4, 4, 0, 0] } }] });
  })();
  (async () => {
    const r = await fetch('/charts/incidents/timeline?window_minutes=720');
    const j = await r.json();
    const el = document.getElementById('c_inc');
    el.innerHTML = '';
    (j.rows || []).forEach(x => {
      const d = document.createElement('div');
      const fmt = dtf();
      d.textContent = `${fmt.format(new Date(x.start))} – ${fmt.format(new Date(x.end))} | ${x.site} | ${x.severity || ''} | conf=${x.confidence}`;
      d.style.padding = '4px 0'; d.style.borderBottom = '1px solid rgba(255,255,255,0.05)'; d.style.fontSize = '0.85rem'; d.style.color = '#cbd5e1';
      el.appendChild(d);
    });
  })();
  (async () => {
    const r = await fetch('/charts/flow/top_apps?window_minutes=60&limit=10');
    const j = await r.json();
    const el = document.getElementById('c_topapps');
    const chart = echarts.init(el, 'dark');
    const cats = (j.rows || []).map(x => x.app);
    const vals = (j.rows || []).map(x => x.bytes);
    chart.setOption({ backgroundColor: 'transparent', xAxis: { type: 'category', data: cats }, yAxis: { type: 'value', name: 'bytes', splitLine: { lineStyle: { color: 'rgba(255,255,255,0.1)' } } }, grid: { top: 30, bottom: 30, left: 50, right: 20 }, series: [{ type: 'bar', data: vals, itemStyle: { borderRadius: [4, 4, 0, 0] } }] });
  })();
  (async () => {
    const r = await fetch('/charts/flow/top_asn?window_minutes=60&limit=10&role=dst&include_names=1');
    const j = await r.json();
    const el = document.getElementById('c_topasn');
    const chart = echarts.init(el, 'dark');
    const cats = (j.rows || []).map(x => x.label || x.asn);
    const vals = (j.rows || []).map(x => x.bytes);
    chart.setOption({ backgroundColor: 'transparent', xAxis: { type: 'category', data: cats }, yAxis: { type: 'value', name: 'bytes', splitLine: { lineStyle: { color: 'rgba(255,255,255,0.1)' } } }, grid: { top: 30, bottom: 30, left: 50, right: 20 }, series: [{ type: 'bar', data: vals, itemStyle: { borderRadius: [4, 4, 0, 0] } }] });
  })();
  (async () => {
    const r = await fetch('/charts/flow/sankey?window_minutes=60&mode=app_to_asn');
    const j = await r.json();
    const el = document.getElementById('c_sankey');
    const chart = echarts.init(el, 'dark');
    chart.setOption({
      backgroundColor: 'transparent',
      tooltip: { trigger: 'item', triggerOn: 'mousemove' },
      series: [{
        type: 'sankey',
        data: j.nodes,
        links: j.links,
        emphasis: { focus: 'adjacency' },
        lineStyle: { color: 'gradient', curveness: 0.5 },
        label: { color: '#ccc' }
      }]
    });
  })();
  (async () => {
    const r = await fetch('/charts/availability/heatmap?window_hours=24');
    const j = await r.json();
    const el = document.getElementById('c_heat');
    const chart = echarts.init(el, 'dark');
    const x = j.hours || [];
    const y = j.sites || [];
    // Build heatmap data [xIndex, yIndex, value]
    const data = [];
    for (let yi = 0; yi < y.length; yi++) {
      for (let xi = 0; xi < x.length; xi++) {
        const v = (j.matrix[yi] || [])[xi];
        if (v !== null && v !== undefined) data.push([xi, yi, Math.round(v * 10) / 10]);
      }
    }
    chart.setOption({
      backgroundColor: 'transparent',
      tooltip: { position: 'top' },
      grid: { height: '70%', top: '10%' },
      xAxis: { type: 'category', data: x, splitArea: { show: true, areaStyle: { color: ['rgba(255,255,255,0.02)', 'rgba(255,255,255,0.05)'] } } },
      yAxis: { type: 'category', data: y, splitArea: { show: true, areaStyle: { color: ['rgba(255,255,255,0.02)', 'rgba(255,255,255,0.05)'] } } },
      visualMap: { min: 0, max: 100, calculable: true, orient: 'horizontal', left: 'center', bottom: '5%', textStyle: { color: '#ccc' } },
      series: [{ name: 'uptime %', type: 'heatmap', data, label: { show: false } }]
    });
  })();
  (async () => {
    const r = await fetch('/charts/sites/map?window_minutes=60');
    const j = await r.json();
    const el = document.getElementById('c_map');
    const chart = echarts.init(el, 'dark');
    const points = (j.sites || []).map(s => ({
      name: s.name,
      value: [s.lon, s.lat, s.availability || 0],
      alarms: s.alarms || {},
      id: s.id
    }));
    const lines = (j.links || []).map(l => ({
      coords: [[l.a.lon, l.a.lat], [l.b.lon, l.b.lat]],
      value: l.util_pct,
      capacity: l.capacity_mbps,
      id: l.id
    }));
    chart.setOption({
      backgroundColor: 'transparent',
      tooltip: {
        formatter: (p) => {
          if (p.seriesType === 'scatter') {
            const v = p.value || []; const a = p.data.alarms || {};
            const avail = (v[2] != null) ? v[2].toFixed(1) + '% up' : 'n/a';
            const sev = Object.entries(a).map(([k, v]) => `${k}:${v}`).join(', ');
            return `${p.data.name}<br/>Avail: ${avail}<br/>Alarms: ${sev}`;
          } else {
            const util = (p.value != null) ? p.value.toFixed(1) + '% util' : 'n/a';
            return `Link ${p.data.id}<br/>${util}<br/>Capacity: ${p.data.capacity} Mbps`;
          }
        }
      },
      geo: { map: 'world', roam: true, label: { show: false }, itemStyle: { areaColor: '#334155', borderColor: '#475569' } },
      visualMap: [
        { min: 0, max: 100, calculable: true, orient: 'vertical', right: '2%', top: 'middle', seriesIndex: 0, text: ['Site up %', ''], textStyle: { color: '#ccc' } },
        { min: 0, max: 100, calculable: true, orient: 'vertical', right: '2%', top: '10%', seriesIndex: 1, text: ['Link util %', ''], textStyle: { color: '#ccc' } }
      ],
      series: [
        {
          name: 'sites', type: 'scatter', coordinateSystem: 'geo', data: points,
          symbolSize: (val) => 8 + (val[2] != null ? Math.max(0, (100 - val[2])) / 15 : 0),
          encode: { tooltip: 2 },
          itemStyle: { color: '#facc15' }
        },
        {
          name: 'links', type: 'lines', coordinateSystem: 'geo', data: lines,
        }
      ]
    });
  })();
  // Health summary refresher
  (function healthLoop() {
    const el = document.getElementById('svc_health');
    const toasts = document.getElementById('toasts');
    const prev = { db: null, stt: null, tts: null, flow: null };
    // Load previous status from localStorage (persist across reloads)
    try {
      const saved = JSON.parse(localStorage.getItem('health_prev') || 'null');
      if (saved && typeof saved === 'object') {
        ['db', 'stt', 'tts', 'flow'].forEach(k => { if (k in saved) prev[k] = saved[k]; });
      }
    } catch { }
    // Request browser notification permission
    if (window.Notification && Notification.permission === 'default') {
      Notification.requestPermission().catch(() => { });
    }
    function showToast(kind, ok, extra) {
      const div = document.createElement('div');
      div.className = 'toast ' + (ok ? 'ok' : 'err');
      const cap = kind.toUpperCase();
      div.textContent = `${cap} ${ok ? 'OK' : 'DOWN'}${extra || ''}`;
      toasts.appendChild(div);
      setTimeout(() => { div.style.opacity = '0'; div.style.transition = 'opacity .4s'; setTimeout(() => div.remove(), 400); }, 5000);
    }
    async function step() {
      try {
        const r = await fetch('/health/summary');
        const j = await r.json();
        const items = [
          ['db', j.db],
          ['stt', j.stt],
          ['tts', j.tts],
          ['flow', j.flow],
        ];
        el.innerHTML = items.map(([k, v]) => {
          const ok = v && v.ok; const extra = v && v.recent ? ` (${v.recent})` : '';
          return `<div><span style="display:inline-block;width:10px;height:10px;border-radius:50%;background:${ok ? '#2ecc71' : '#e74c3c'};margin-right:8px;"></span>${k.toUpperCase()} ${ok ? 'OK' : 'DOWN'}${extra}</div>`;
        }).join('');
        // LLM metrics
        const lm = j.llm || { count: 0, avg_ms: 0 };
        document.getElementById('llm_metrics').innerHTML = `<div><b>Requests:</b> ${lm.count}</div><div><b>Avg latency:</b> ${Math.round(lm.avg_ms)} ms</div>`;
        // Detect transitions and toast
        items.forEach(([k, v]) => {
          const ok = !!(v && v.ok);
          if (prev[k] === null) { prev[k] = ok; return; }
          if (ok !== prev[k]) {
            const extra = (k === 'flow' && v && v.recent) ? ` (${v.recent})` : '';
            showToast(k, ok, extra);
            // Browser notification on DOWN
            if (!ok && window.Notification && Notification.permission === 'granted') {
              try { new Notification(`${k.toUpperCase()} DOWN`, { body: `Service reported down${extra}` }); } catch (e) { }
            }
            prev[k] = ok;
            localStorage.setItem('health_prev', JSON.stringify(prev));
          }
        });
      } catch {
        el.innerHTML = '<div>Service Unreachable</div>';
      } finally {
        setTimeout(step, 10000);
      }
    }
    step();
  })();
