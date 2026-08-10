// Smart Greenhouse Web Application
// Live updates arrive over Server-Sent Events (with a polling fallback),
// actions go through the JSON API.

const ZONE_POSITIONS = {
    A: { top: '25%', left: '25%' },
    B: { top: '25%', left: '75%' },
    C: { top: '75%', left: '25%' },
    D: { top: '75%', left: '75%' },
    DOCK: { top: '50%', left: '50%' },
};

const ACTUATOR_META = {
    heater: { icon: 'fa-fire', label: 'Heater' },
    cooling_fan: { icon: 'fa-fan', label: 'Cooling Fan' },
    humidifier: { icon: 'fa-cloud-rain', label: 'Humidifier' },
    dehumidifier: { icon: 'fa-compress-alt', label: 'Dehumidifier' },
    irrigation: { icon: 'fa-shower', label: 'Irrigation' },
    lights: { icon: 'fa-lightbulb', label: 'Grow Lights' },
    co2_injector: { icon: 'fa-smog', label: 'CO2 Injector' },
    nutrient_pump: { icon: 'fa-vial', label: 'Nutrient Pump' },
};

const ZONE_CHART_COLORS = { A: '#2e7d32', B: '#1976d2', C: '#f57c00', D: '#7b1fa2' };

class GreenhouseApp {
    constructor() {
        this.state = null;
        this.selectedZone = 'A';
        this.crops = {};
        this.chart = null;
        this.eventSource = null;
        this.pollTimer = null;
        this.voiceActive = false;
        this.recognition = null;
        this.init();
    }

    init() {
        this.restoreAccessibility();
        this.setupEventListeners();
        this.connectStream();
        this.loadCrops();
        this.setupChart();
        this.refreshChart();
        this.refreshAdvice();
        this.setupVoiceRecognition();
        setInterval(() => this.refreshChart(), 30000);
        setInterval(() => this.refreshAdvice(), 20000);
    }

    // ------------------------------------------------------------- streaming
    connectStream() {
        if (!window.EventSource) {
            this.startPolling();
            return;
        }
        this.eventSource = new EventSource('/api/stream');
        this.eventSource.onmessage = (event) => {
            try {
                this.applyState(JSON.parse(event.data));
            } catch (err) {
                console.error('Bad SSE payload:', err);
            }
        };
        this.eventSource.onerror = () => {
            // Browser retries automatically; also poll so UI never freezes
            if (!this.pollTimer) this.startPolling();
        };
        this.eventSource.onopen = () => this.stopPolling();
    }

    startPolling() {
        if (this.pollTimer) return;
        this.pollTimer = setInterval(async () => {
            try {
                const response = await fetch('/api/data');
                const data = await response.json();
                if (!data.error) this.applyState(data);
            } catch (err) { /* server briefly unavailable */ }
        }, 2500);
    }

    stopPolling() {
        if (this.pollTimer) {
            clearInterval(this.pollTimer);
            this.pollTimer = null;
        }
    }

    // ------------------------------------------------------------- rendering
    applyState(data) {
        this.state = data;
        this.renderClock(data.clock, data.weather);
        this.renderSensors(data.sensors);
        this.renderAlerts(data.alerts);
        this.renderActuators(data.actuators);
        this.renderRobot(data.robot);
        this.renderZones(data.zones);
        this.renderSelectedZone();
        document.body.classList.toggle('night-mode', !data.clock.is_day);
        const icon = document.getElementById('dayNightIcon');
        if (icon) {
            icon.innerHTML = data.clock.is_day
                ? '<i class="fas fa-sun"></i>' : '<i class="fas fa-moon"></i>';
        }
    }

    renderClock(clock, weather) {
        document.getElementById('simClock').textContent = clock.sim_time;
        document.getElementById('simDay').textContent = clock.sim_day;
        const weatherIcon = document.getElementById('weatherIcon');
        weatherIcon.textContent = weather.icon;
        weatherIcon.title = weather.label;
    }

    renderSensors(sensors) {
        const container = document.getElementById('sensorValues');
        if (!container) return;
        const cards = [
            ['fa-thermometer-half', 'Temperature', `${sensors.temperature}°C`],
            ['fa-tint', 'Humidity', `${sensors.humidity}%`],
            ['fa-ruler-vertical', 'Soil Moisture', `${sensors.soil_moisture}%`],
            ['fa-sun', 'Light', `${sensors.light_intensity} (${Math.round(sensors.light_lux).toLocaleString()} lx)`],
            ['fa-wind', 'CO2 Level', `${sensors.co2_level} ppm`],
            ['fa-flask', 'pH Level', `${sensors.ph_level}`],
            ['fa-seedling', 'Nutrients', `${sensors.nutrient_level}%`],
        ];
        container.innerHTML = cards.map(([icon, name, value]) => `
            <div class="sensor-card">
                <div class="sensor-icon"><i class="fas ${icon}"></i></div>
                <div>
                    <div class="sensor-name">${name}</div>
                    <div class="sensor-value">${value}</div>
                </div>
            </div>`).join('');
    }

    renderAlerts(alerts) {
        const feed = document.getElementById('alertFeed');
        const count = document.getElementById('alertCount');
        if (!feed) return;
        if (!alerts || alerts.length === 0) {
            feed.innerHTML = '<div class="text-muted small">No alerts — all good! ✅</div>';
            count.style.display = 'none';
            return;
        }
        count.textContent = alerts.length;
        count.style.display = 'inline-block';
        feed.innerHTML = alerts.map((a) => {
            const time = new Date(a.ts * 1000).toLocaleTimeString();
            return `<div class="alert-item ${a.severity}">
                <div>${this.escapeHtml(a.message)}</div>
                <div class="alert-time">${a.severity.toUpperCase()} · ${time}</div>
            </div>`;
        }).join('');
    }

    renderActuators(actuators) {
        const container = document.getElementById('actuatorControls');
        if (!container) return;
        container.innerHTML = Object.entries(ACTUATOR_META).map(([key, meta]) => {
            const status = actuators[key];
            if (!status) return '';
            const stateCls = status.is_on ? 'on' : 'off';
            const mode = status.mode || 'manual';
            return `<div class="actuator-card ${stateCls}" data-actuator="${key}">
                <div class="actuator-body" data-actuator="${key}" role="button"
                     title="Click to toggle (switches to manual)">
                    <div class="actuator-icon"><i class="fas ${meta.icon}"></i></div>
                    <div>
                        <div class="actuator-name">${meta.label}</div>
                        <div class="actuator-state-label">${status.is_on ? 'ON' : 'OFF'}</div>
                    </div>
                </div>
                <button class="mode-switch ${mode}" data-actuator="${key}" data-mode="${mode}"
                        title="Click to switch to ${mode === 'auto' ? 'manual' : 'auto'} mode">
                    ${mode.toUpperCase()}
                </button>
            </div>`;
        }).join('');

        container.querySelectorAll('.actuator-body').forEach((el) => {
            el.addEventListener('click', () => this.toggleActuator(el.dataset.actuator));
        });
        container.querySelectorAll('.mode-switch').forEach((el) => {
            el.addEventListener('click', (event) => {
                event.stopPropagation();
                const next = el.dataset.mode === 'auto' ? 'manual' : 'auto';
                this.setActuatorMode(el.dataset.actuator, next);
            });
        });
    }

    renderRobot(robot) {
        const positionLabel = robot.current_position === 'DOCK'
            ? 'Charging dock' : `Zone ${robot.current_position}`;
        document.getElementById('robotPosition').textContent = positionLabel;
        document.getElementById('robotState').textContent = robot.state.replace(/_/g, ' ');

        // Battery
        const level = robot.battery_level;
        document.getElementById('batteryLevel').textContent = `${level}%`;
        const bar = document.getElementById('batteryBar');
        bar.style.width = `${level}%`;
        bar.classList.remove('bg-success', 'bg-warning', 'bg-danger');
        bar.classList.add(level > 50 ? 'bg-success' : level > 20 ? 'bg-warning' : 'bg-danger');

        // Position indicator
        const indicator = document.getElementById('robot-indicator');
        const pos = ZONE_POSITIONS[robot.current_position];
        if (indicator && pos) {
            indicator.style.top = pos.top;
            indicator.style.left = pos.left;
        }
        indicator.classList.toggle('charging', robot.state === 'charging');
        indicator.classList.toggle('working',
            ['watering', 'applying_manure', 'applying_fertilizer'].includes(robot.state));

        // Task queue
        const queueEl = document.getElementById('taskQueue');
        const tasks = robot.task_queue || [];
        if (tasks.length === 0 && robot.state === 'idle') {
            queueEl.innerHTML = '<span class="text-muted small">Task queue is empty.</span>';
        } else {
            const runningChip = robot.state !== 'idle'
                ? `<span class="task-chip running"><i class="fas fa-play"></i> ${robot.state.replace(/_/g, ' ')}</span>`
                : '';
            queueEl.innerHTML = runningChip + tasks.map((t) =>
                `<span class="task-chip">${t.type}${t.zone ? ' ' + t.zone : ''}</span>`).join('');
        }
    }

    renderZones(zones) {
        Object.entries(zones).forEach(([zone, info]) => {
            const cell = document.getElementById(`zone-cell-${zone}`);
            if (cell) cell.classList.toggle('selected', zone === this.selectedZone);
            const icon = document.getElementById(`cropIcon-${zone}`);
            if (icon) icon.textContent = info.plant.crop_icon;
            const stage = document.getElementById(`stage-${zone}`);
            if (stage) {
                stage.textContent = `${info.plant.stage.name} · ${Math.round(info.plant.progress)}%`;
            }
            const dot = document.getElementById(`health-${zone}`);
            if (dot) {
                const health = info.plant.health;
                dot.style.backgroundColor =
                    health >= 0.8 ? '#28a745' : health >= 0.5 ? '#ffc107' : '#dc3545';
                dot.title = `Health ${Math.round(health * 100)}%`;
            }
        });
    }

    renderSelectedZone() {
        if (!this.state) return;
        const zone = this.selectedZone;
        const info = this.state.zones[zone];
        if (!info) return;
        document.getElementById('selZoneName').textContent = zone;
        document.getElementById('selZoneCrop').textContent = info.plant.crop_name;
        document.getElementById('selZoneStageIcon').textContent = info.plant.stage.icon;
        document.getElementById('selZoneStage').textContent = info.plant.stage.name;
        document.getElementById('selZoneHealth').textContent =
            `${Math.round(info.plant.health * 100)}%`;
        document.getElementById('selZoneHarvests').textContent = info.plant.harvest_count;

        const bar = document.getElementById('growthBar');
        const progress = Math.round(info.plant.progress);
        bar.style.width = `${progress}%`;
        bar.textContent = `${progress}%`;
        bar.classList.toggle('bg-danger', info.plant.ready);
        bar.classList.toggle('bg-success', !info.plant.ready);

        document.getElementById('harvestBtn').disabled = !info.plant.ready;

        const cropSelect = document.getElementById('cropSelect');
        if (cropSelect && cropSelect.value !== info.plant.crop
                && !cropSelect.matches(':focus')) {
            cropSelect.value = info.plant.crop;
        }

        const s = info.sensors;
        const cells = [
            ['Temp', `${s.temperature}°C`], ['Humidity', `${s.humidity}%`],
            ['Moisture', `${s.soil_moisture}%`], ['Light', s.light_intensity],
            ['CO2', `${s.co2_level}`], ['pH', `${s.ph_level}`],
            ['Nutrients', `${s.nutrient_level}%`],
        ];
        document.getElementById('selZoneSensors').innerHTML = cells.map(([k, v]) => `
            <div class="col-6 col-md-3">
                <div class="border rounded p-1 px-2 small" style="border-color:var(--panel-border)!important;">
                    <span class="text-muted">${k}</span> <strong>${v}</strong>
                </div>
            </div>`).join('');
    }

    // --------------------------------------------------------------- actions
    async post(url, body) {
        try {
            const response = await fetch(url, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(body || {}),
            });
            const result = await response.json();
            this.toast(result.message || result.error || 'Done',
                result.success === false);
            return result;
        } catch (err) {
            this.toast(`Request failed: ${err.message}`, true);
            return { success: false, error: err.message };
        }
    }

    toggleActuator(name) { return this.post('/api/toggle_actuator', { actuator: name }); }
    setActuatorMode(name, mode) { return this.post('/api/actuator_mode', { actuator: name, mode }); }
    moveRobot(zone) { return this.post('/api/move_robot', { zone }); }

    async zoneOp(url, zone, effect) {
        const result = await this.post(url, { zone });
        if (result.success && effect) this.showZoneEffect(zone, effect);
        return result;
    }

    waterZone(zone) { return this.zoneOp('/api/water_zone', zone, '💧'); }
    manureZone(zone) { return this.zoneOp('/api/manure_zone', zone, '💩'); }
    fertilizeZone(zone) { return this.zoneOp('/api/fertilize_zone', zone, '🌿'); }
    harvestZone(zone) { return this.zoneOp('/api/harvest_zone', zone, '🧺'); }

    showZoneEffect(zone, symbol) {
        const layout = document.getElementById('greenhouseLayout');
        const pos = ZONE_POSITIONS[zone];
        if (!layout || !pos) return;
        const el = document.createElement('div');
        el.className = 'zone-effect';
        el.textContent = symbol;
        el.style.top = pos.top;
        el.style.left = pos.left;
        layout.appendChild(el);
        setTimeout(() => el.remove(), 2000);
    }

    selectZone(zone) {
        this.selectedZone = zone;
        if (this.state) {
            this.renderZones(this.state.zones);
            this.renderSelectedZone();
        }
    }

    // ------------------------------------------------------------------ crops
    async loadCrops() {
        try {
            const response = await fetch('/api/crops');
            const data = await response.json();
            this.crops = data.crops || {};
            const select = document.getElementById('cropSelect');
            select.innerHTML = Object.entries(this.crops).map(([key, crop]) =>
                `<option value="${key}">${crop.icon} ${crop.name}</option>`).join('');
        } catch (err) {
            console.error('Failed to load crops:', err);
        }
    }

    // ------------------------------------------------------------------ chart
    setupChart() {
        const ctx = document.getElementById('historyChart');
        if (!ctx || !window.Chart) return;
        this.chart = new Chart(ctx, {
            type: 'line',
            data: { datasets: [] },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                animation: false,
                interaction: { mode: 'nearest', intersect: false },
                scales: {
                    x: { type: 'linear', ticks: { callback: (v) => new Date(v).toLocaleTimeString() } },
                    y: { beginAtZero: false },
                },
                plugins: {
                    tooltip: { callbacks: {
                        title: (items) => new Date(items[0].parsed.x).toLocaleTimeString(),
                    } },
                },
            },
        });
    }

    async refreshChart() {
        if (!this.chart) return;
        const metric = document.getElementById('chartMetric').value;
        const minutes = document.getElementById('chartRange').value;
        try {
            const response = await fetch(`/api/history?minutes=${minutes}`);
            const data = await response.json();
            const rows = data.history || [];
            const byZone = { A: [], B: [], C: [], D: [] };
            rows.forEach((row) => {
                if (byZone[row.zone] && row[metric] !== null) {
                    byZone[row.zone].push({ x: row.ts * 1000, y: row[metric] });
                }
            });
            this.chart.data.datasets = Object.entries(byZone).map(([zone, points]) => ({
                label: `Zone ${zone}`,
                data: points,
                borderColor: ZONE_CHART_COLORS[zone],
                backgroundColor: ZONE_CHART_COLORS[zone],
                borderWidth: 2,
                pointRadius: 0,
                tension: 0.25,
            }));
            this.chart.update();
        } catch (err) {
            console.error('Failed to refresh chart:', err);
        }
    }

    // ---------------------------------------------------------------- advisor
    async refreshAdvice() {
        try {
            const response = await fetch('/api/advisor');
            const data = await response.json();
            const feed = document.getElementById('advisorFeed');
            feed.innerHTML = (data.suggestions || []).slice(0, 6).map((s) =>
                `<div class="advice-item ${s.priority}">${this.escapeHtml(s.text)}</div>`).join('');
        } catch (err) { /* transient */ }
    }

    async sendChat(text) {
        if (!text.trim()) return;
        const log = document.getElementById('chatLog');
        log.insertAdjacentHTML('beforeend',
            `<div class="chat-msg user">${this.escapeHtml(text)}</div>`);
        log.scrollTop = log.scrollHeight;
        const result = await this.post('/api/assistant', { message: text });
        const reply = result.reply || 'Sorry, something went wrong.';
        log.insertAdjacentHTML('beforeend',
            `<div class="chat-msg bot">${this.escapeHtml(reply)}</div>`);
        log.scrollTop = log.scrollHeight;
        return reply;
    }

    // --------------------------------------------------------------- settings
    async loadSettings() {
        const form = document.getElementById('settingsForm');
        try {
            const response = await fetch('/api/settings');
            const data = await response.json();
            form.innerHTML = Object.entries(data.schema).map(([key, spec]) => {
                const value = data.settings[key];
                if (spec.type === 'range') {
                    return `<div class="mb-2">
                        <label class="form-label small mb-1">${spec.label}</label>
                        <div class="input-group input-group-sm">
                            <input type="number" step="any" class="form-control" data-key="${key}"
                                   data-part="0" value="${value[0]}">
                            <span class="input-group-text">to</span>
                            <input type="number" step="any" class="form-control" data-key="${key}"
                                   data-part="1" value="${value[1]}">
                        </div>
                    </div>`;
                }
                return `<div class="mb-2">
                    <label class="form-label small mb-1">${spec.label}</label>
                    <input type="number" step="any" class="form-control form-control-sm"
                           data-key="${key}" value="${value}"
                           ${spec.min !== undefined ? `min="${spec.min}"` : ''}
                           ${spec.max !== undefined ? `max="${spec.max}"` : ''}>
                </div>`;
            }).join('');
        } catch (err) {
            form.innerHTML = `<div class="text-danger">Failed to load settings: ${err.message}</div>`;
        }
    }

    async saveSettings() {
        const form = document.getElementById('settingsForm');
        const payload = {};
        form.querySelectorAll('input[data-key]').forEach((input) => {
            const key = input.dataset.key;
            const value = parseFloat(input.value);
            if (input.dataset.part !== undefined) {
                if (!Array.isArray(payload[key])) payload[key] = [null, null];
                payload[key][parseInt(input.dataset.part, 10)] = value;
            } else {
                payload[key] = value;
            }
        });
        const result = await this.post('/api/settings', payload);
        if (result.success) {
            bootstrap.Modal.getInstance(document.getElementById('settingsModal'))?.hide();
        }
    }

    // ----------------------------------------------------------- accessibility
    restoreAccessibility() {
        if (localStorage.getItem('gh-large-text') === '1') {
            document.body.classList.add('large-text');
        }
        if (localStorage.getItem('gh-high-contrast') === '1') {
            document.body.classList.add('high-contrast');
        }
    }

    toggleLargeText() {
        const on = document.body.classList.toggle('large-text');
        localStorage.setItem('gh-large-text', on ? '1' : '0');
    }

    toggleHighContrast() {
        const on = document.body.classList.toggle('high-contrast');
        localStorage.setItem('gh-high-contrast', on ? '1' : '0');
    }

    // ------------------------------------------------------------------ voice
    setupVoiceRecognition() {
        // Intent table: matcher functions receive the lower-cased transcript
        // and the extracted zone (may be null).
        this.voiceIntents = [
            {
                match: (t) => /\b(water|watering)\b/.test(t),
                needsZone: true,
                run: (zone) => this.waterZone(zone),
                say: (zone) => `Watering zone ${zone}`,
            },
            {
                match: (t) => /\b(manure|poop|compost)\b/.test(t),
                needsZone: true,
                run: (zone) => this.manureZone(zone),
                say: (zone) => `Applying manure to zone ${zone}`,
            },
            {
                match: (t) => /\b(fertili[sz]e|fertili[sz]er)\b/.test(t),
                needsZone: true,
                run: (zone) => this.fertilizeZone(zone),
                say: (zone) => `Fertilizing zone ${zone}`,
            },
            {
                match: (t) => /\b(harvest|pick)\b/.test(t),
                needsZone: true,
                run: (zone) => this.harvestZone(zone),
                say: (zone) => `Harvesting zone ${zone}`,
            },
            {
                match: (t) => /\b(move|go|send|drive)\b/.test(t),
                needsZone: true,
                run: (zone) => this.moveRobot(zone),
                say: (zone) => `Sending robot to zone ${zone}`,
            },
            {
                match: (t) => /\b(charge|charging|battery dock|recharge)\b/.test(t),
                run: () => this.post('/api/charge_robot'),
                say: () => 'Sending robot to the charging dock',
            },
            {
                match: (t) => /\b(day|night)\b/.test(t) && /\b(toggle|switch|skip|change)\b/.test(t),
                run: () => this.post('/api/toggle_day_night'),
                say: () => 'Skipping to the next day-night change',
            },
        ];

        // Actuator on/off intents
        const actuatorAliases = {
            heater: ['heater', 'heating'],
            cooling_fan: ['cooling fan', 'fan', 'cooler'],
            humidifier: ['humidifier'],
            dehumidifier: ['dehumidifier', 'de humidifier'],
            irrigation: ['irrigation', 'sprinkler', 'sprinklers'],
            lights: ['lights', 'light', 'grow lights', 'lamp'],
            co2_injector: ['co2', 'co2 injector', 'carbon dioxide'],
            nutrient_pump: ['nutrient pump', 'nutrients pump', 'pump'],
        };
        Object.entries(actuatorAliases).forEach(([key, aliases]) => {
            this.voiceIntents.push({
                match: (t) => /\bturn (on|off)\b/.test(t)
                    && aliases.some((alias) => t.includes(alias)),
                run: (zone, t) => {
                    const on = /\bturn on\b/.test(t);
                    return this.post('/api/toggle_actuator', { actuator: key, state: on });
                },
                say: (zone, t) => `Turning ${/\bturn on\b/.test(t) ? 'on' : 'off'} the ${ACTUATOR_META[key].label}`,
            });
        });
    }

    async processVoiceCommand(transcript) {
        const text = transcript.toLowerCase();
        this.showVoiceFeedback(transcript, 'Processing…');
        const zoneMatch = text.match(/zone\s+([a-d])\b/) || text.match(/\b([a-d])\s*zone\b/);
        const zone = zoneMatch ? zoneMatch[1].toUpperCase() : null;

        for (const intent of this.voiceIntents) {
            if (!intent.match(text)) continue;
            const targetZone = zone || (intent.needsZone ? this.selectedZone : null);
            if (intent.needsZone && !targetZone) continue;
            const response = intent.say(targetZone, text);
            this.showVoiceFeedback(transcript, response);
            this.speak(response);
            await intent.run(targetZone, text);
            return true;
        }

        // No direct intent — hand the question to the assistant
        const reply = await this.sendChat(transcript);
        this.showVoiceFeedback(transcript, reply);
        this.speak(reply);
        return true;
    }

    toggleVoiceRecognition() {
        this.voiceActive = !this.voiceActive;
        const button = document.getElementById('voiceControl');
        if (this.voiceActive) {
            button.classList.add('recording');
            this.startVoiceRecognition();
        } else {
            if (this.recognition) {
                this.recognition.stop();
                this.recognition = null;
            }
            button.classList.remove('recording');
            this.hideVoiceFeedback();
        }
    }

    startVoiceRecognition() {
        const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
        if (!SpeechRecognition) {
            this.showVoiceFeedback('—', 'Voice recognition is not supported in this browser. Try Chrome or Edge.');
            this.voiceActive = false;
            document.getElementById('voiceControl').classList.remove('recording');
            return;
        }
        this.recognition = new SpeechRecognition();
        this.recognition.continuous = true;
        this.recognition.interimResults = false;
        this.recognition.lang = 'en-US';
        this.recognition.onstart = () => this.showVoiceFeedback('Listening…', 'Say a command, e.g. "water zone B"');
        this.recognition.onresult = (event) => {
            const transcript = event.results[event.results.length - 1][0].transcript;
            this.processVoiceCommand(transcript);
        };
        this.recognition.onerror = (event) => {
            this.showVoiceFeedback('Error', `Speech recognition error: ${event.error}`);
        };
        this.recognition.onend = () => {
            if (this.voiceActive && this.recognition) this.recognition.start();
        };
        try {
            this.recognition.start();
        } catch (err) {
            this.showVoiceFeedback('Error', 'Could not start voice recognition.');
        }
    }

    showVoiceFeedback(command, response) {
        const feedback = document.getElementById('voiceFeedback');
        document.getElementById('voiceCommandText').textContent = command;
        document.getElementById('voiceResponseText').textContent = response;
        feedback.style.display = 'block';
    }

    hideVoiceFeedback() {
        document.getElementById('voiceFeedback').style.display = 'none';
    }

    speak(message) {
        if ('speechSynthesis' in window) {
            window.speechSynthesis.speak(new SpeechSynthesisUtterance(message));
        }
    }

    // ------------------------------------------------------------------- misc
    toast(message, isError = false) {
        const holder = document.getElementById('toastHolder');
        const el = document.createElement('div');
        el.className = `gh-toast${isError ? ' error' : ''}`;
        el.textContent = message;
        holder.appendChild(el);
        setTimeout(() => el.remove(), 3500);
    }

    escapeHtml(text) {
        const div = document.createElement('div');
        div.textContent = text;
        return div.innerHTML;
    }

    // ------------------------------------------------------------ event wiring
    setupEventListeners() {
        const on = (id, event, handler) => {
            const el = document.getElementById(id);
            if (el) el.addEventListener(event, handler);
        };

        on('dayNightToggle', 'click', () => this.post('/api/toggle_day_night'));
        on('largeTextToggle', 'click', () => this.toggleLargeText());
        on('contrastToggle', 'click', () => this.toggleHighContrast());
        on('voiceControl', 'click', () => this.toggleVoiceRecognition());

        on('waterZoneBtn', 'click', () => this.waterZone(this.selectedZone));
        on('manureZoneBtn', 'click', () => this.manureZone(this.selectedZone));
        on('fertilizeZoneBtn', 'click', () => this.fertilizeZone(this.selectedZone));
        on('harvestBtn', 'click', () => this.harvestZone(this.selectedZone));
        on('moveRobotBtn', 'click', () => this.moveRobot(this.selectedZone));

        on('chargeBtn', 'click', () => this.post('/api/charge_robot'));
        on('clearQueueBtn', 'click', () => this.post('/api/clear_queue'));

        document.querySelectorAll('.zone-cell').forEach((cell) => {
            cell.addEventListener('click', () => this.selectZone(cell.dataset.zone));
        });

        on('cropSelect', 'change', (event) =>
            this.post('/api/set_crop', { zone: this.selectedZone, crop: event.target.value }));

        on('chartMetric', 'change', () => this.refreshChart());
        on('chartRange', 'change', () => this.refreshChart());
        on('refreshAdvice', 'click', () => this.refreshAdvice());

        on('chatSend', 'click', () => {
            const input = document.getElementById('chatInput');
            this.sendChat(input.value);
            input.value = '';
        });
        on('chatInput', 'keydown', (event) => {
            if (event.key === 'Enter') {
                this.sendChat(event.target.value);
                event.target.value = '';
            }
        });

        const settingsModal = document.getElementById('settingsModal');
        if (settingsModal) {
            settingsModal.addEventListener('show.bs.modal', () => this.loadSettings());
        }
        on('saveSettings', 'click', () => this.saveSettings());
    }
}

document.addEventListener('DOMContentLoaded', () => {
    window.greenhouseApp = new GreenhouseApp();
});
