(function () {
    const $ = id => document.getElementById(id);
    const panels = { planner: $("plannerPanel"), timeline: $("timelinePanel") };
    const navs = { planner: $("plannerNav"), timeline: $("timelineNav") };
    const esc = s => String(s ?? "").replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
    const load = k => { try { return JSON.parse(localStorage.getItem(k)); } catch { return null; } };

    function user() {
        const e = localStorage.getItem("helpmate_current_user");
        const all = load("helpmate_users") || {};
        return e ? all[e] : null;
    }
    function analysis() {
        const u = user();
        const saved = u && load("helpmate_tx_" + u.email);
        return saved && saved.analysis ? saved.analysis : null;
    }

    // ----- opening and closing (same behavior as the other panels)
    function hideAllPanels() {
        ["transcriptPanel", "profilePanel"].forEach(id => { $(id).hidden = true; });
        document.querySelectorAll(".nav-item").forEach(n => n.classList.remove("active"));
    }
    function open(name) {
        welcome.hidden = true;
        messages.hidden = true;
        hideAllPanels();
        Object.entries(panels).forEach(([k, p]) => { p.hidden = k !== name; });
        navs[name].classList.add("active");
        (name === "planner" ? renderPlanner : renderTimeline)();
        panels[name].scrollIntoView({ behavior: "smooth", block: "start" });
    }
    function closeMine() {
        if (panels.planner.hidden && panels.timeline.hidden) return;
        Object.values(panels).forEach(p => { p.hidden = true; });
        Object.values(navs).forEach(n => n.classList.remove("active"));
        messages.hidden = false;
        welcome.hidden = messages.children.length > 0;
    }
    function hideMine() {
        Object.values(panels).forEach(p => { p.hidden = true; });
        Object.values(navs).forEach(n => n.classList.remove("active"));
    }
    navs.planner.addEventListener("click", () => open("planner"));
    navs.timeline.addEventListener("click", () => open("timeline"));
    chatForm.addEventListener("submit", closeMine, true);
    document.querySelectorAll("[data-prompt]").forEach(b => b.addEventListener("click", closeMine, true));
    $("newChat").addEventListener("click", closeMine, true);
    $("transcriptNav").addEventListener("click", hideMine, true);
    $("profileNav").addEventListener("click", hideMine, true);

    function emptyState(el) {
        el.innerHTML = `<div class="tp-card"><strong>Upload your transcript first</strong>
            <p class="tp-note">This tool uses your transcript to know what you have finished.</p>
            <button class="tp-button" type="button" id="goUpload" style="margin-top:6px">Check my transcript</button></div>`;
        $("goUpload").onclick = () => $("transcriptNav").click();
    }

    // ----- terms
    function nextTerm() {
        const d = new Date(), m = d.getMonth() + 1, y = d.getFullYear();
        if (m >= 10) return { season: "Spring", year: y + 1 };
        if (m <= 4) return { season: "Spring", year: y };
        return { season: "Fall", year: y };
    }
    const advance = t => t.season === "Spring" ? { season: "Fall", year: t.year } : { season: "Spring", year: t.year + 1 };
    const label = t => `${t.season} ${t.year}`;

    // ----- semester planner
    function renderPlanner() {
        const el = $("plannerBody"), a = analysis();
        if (!a) return emptyState(el);
        const u = user();
        const inProg = (a.in_progress || []).map(r => r.code);
        const retakeCodes = new Set((a.retake || []).map(r => r.code));
        const rows = a.remaining || [];
        const t0 = nextTerm();
        let season = t0.season;

        const stillMissing = (r, assume) => (r.missing || []).filter(m =>
            !(assume && inProg.some(code => m.includes(code))));

        el.innerHTML = `<div class="tp-card">
            <div class="plan-controls">
              <label>Term <select id="plSeason"><option>Spring</option><option>Fall</option></select></label>
              <label class="check"><input type="checkbox" id="plAssume" checked> Assume I pass my current courses${inProg.length ? " (" + esc(inProg.join(", ")) + ")" : ""}</label>
              <button class="tp-choose" type="button" id="plSuggest">Suggest a schedule</button>
            </div>
            <div class="plan-list" id="plList">${rows.map((r, i) => `
              <label class="plan-row">
                <input type="checkbox" data-i="${i}">
                <span class="tp-pill ${retakeCodes.has(r.code) ? "bad" : ""}">${esc(r.code)}</span>
                <span class="plan-title">${esc(r.title)}<small>${esc(r.semester || "")}${r.offered ? " · Offered " + esc(r.offered) : ""}${retakeCodes.has(r.code) ? " · Retake" : ""}</small></span>
                <span class="plan-cr">${esc(r.credits)} cr</span>
              </label>`).join("")}</div></div>
            <div class="tp-section" id="plResult"></div>`;
        $("plSeason").value = season;

        const boxes = () => Array.from(el.querySelectorAll("#plList input"));
        const chosen = () => boxes().filter(b => b.checked).map(b => rows[+b.dataset.i]);
        const assume = () => $("plAssume").checked;

        function evaluate() {
            const sel = chosen(), codes = sel.map(r => r.code);
            const credits = sel.reduce((n, r) => n + (+r.credits || 0), 0);
            const warn = [], note = [];
            sel.forEach(r => {
                const miss = stillMissing(r, assume());
                if (miss.length) {
                    const together = miss.filter(m => codes.some(c => m.includes(c)));
                    if (together.length) warn.push(`${r.code} needs ${together.join(", ")} finished first, so they can't be taken in the same semester.`);
                    const rest = miss.filter(m => !together.includes(m));
                    if (rest.length) warn.push(`${r.code}: your transcript doesn't yet show ${rest.join(", ")}.`);
                }
                if (r.needs_permission) warn.push(`${r.code} needs departmental permission. ${r.prereq_text || ""}`);
                if (r.offered && !r.offered.toLowerCase().includes(season.toLowerCase()))
                    warn.push(`${r.code} is usually offered ${r.offered}, not ${season}.`);
                if (r.term_note) note.push(`${r.code}: the prerequisite depends on the term you started, so ask your advisor which applies.`);
                if (retakeCodes.has(r.code)) note.push(`Good call retaking ${r.code}.${r.blocks && r.blocks.length ? " It unlocks " + r.blocks.join(", ") + "." : ""}`);
            });
            const upper = sel.filter(r => /^(COSC|MATH) [34]\d\d/.test(r.code)).length;
            if (credits > 18) warn.push(`${credits} credits is a heavy load. Most students take 12 to 16.`);
            else if (upper >= 4) warn.push(`${upper} upper-level courses in one term is a lot of work at once.`);
            if (sel.length && credits < 12) warn.push(u && u.intl
                ? `${credits} credits is below full-time (12). F-1 students must stay full-time unless their DSO approves a reduced load.`
                : `${credits} credits is below full-time (12), which can affect financial aid.`);

            let h = `<h3>${sel.length ? sel.length + " courses · " + credits + " credits · " + esc(season) : "Pick some courses"}</h3>`;
            if (sel.length) {
                h += warn.length
                    ? warn.map(w => `<div class="plan-msg bad">${esc(w)}</div>`).join("")
                    : `<div class="plan-msg ok">Looks good: no missing prerequisites or term conflicts found.</div>`;
                h += note.map(w => `<div class="plan-msg">${esc(w)}</div>`).join("");
            } else h += `<p class="tp-note">Select courses above, or press Suggest a schedule.</p>`;
            h += `<p class="tp-note">Based on the official course pages. Check the Schedule of Classes for sections and confirm with your advisor before registering.</p>`;
            $("plResult").innerHTML = h;
        }

        el.addEventListener("change", evaluate);
        $("plSeason").addEventListener("change", () => { season = $("plSeason").value; evaluate(); });
        $("plSuggest").addEventListener("click", () => {
            season = $("plSeason").value;
            const pick = [];
            let cr = 0;
            const ordered = rows.map((r, i) => ({ r, i })).sort((x, y) =>
                (retakeCodes.has(y.r.code) - retakeCodes.has(x.r.code)) || (x.i - y.i));
            for (const { r, i } of ordered) {
                const ready = r.ready || (stillMissing(r, assume()).length === 0);
                const offeredOk = !r.offered || r.offered.toLowerCase().includes(season.toLowerCase());
                if (!ready || r.needs_permission || !offeredOk) continue;
                if (cr + (+r.credits || 0) > 16) continue;
                pick.push(i); cr += +r.credits || 0;
                if (cr >= 15) break;
            }
            boxes().forEach(b => { b.checked = pick.includes(+b.dataset.i); });
            evaluate();
        });
        evaluate();
    }

    // ----- graduation timeline
    function parseGoal(text) {
        const m = /(spring|fall|summer)\s+(20\d\d)/i.exec(text || "");
        return m ? { season: m[1][0].toUpperCase() + m[1].slice(1).toLowerCase(), year: +m[2] } : null;
    }
    const termIndex = t => t.year * 2 + (t.season === "Fall" ? 1 : 0);

    function renderTimeline() {
        const el = $("timelineBody"), a = analysis();
        if (!a) return emptyState(el);
        const u = user();
        const left = a.credits.left, n = a.credits.semesters_left_estimate;
        if (!n) { el.innerHTML = `<div class="tp-card"><strong>You've met the credit total.</strong><p class="tp-note">Check Degree Works to confirm every requirement is complete.</p></div>`; return; }

        const retakes = (a.retake || []);
        const holding = retakes.filter(r => r.blocks && r.blocks.length);
        const slip = holding.length ? 1 : 0;

        let t = nextTerm();
        const boxes = [];
        let remaining = left;
        for (let i = 0; i < n + slip; i++) {
            const real = i < n;
            const cr = real ? Math.min(15, remaining) : 0;
            if (real) remaining -= cr;
            boxes.push({ term: t, cr, buffer: !real });
            t = advance(t);
        }
        const finish = boxes[n - 1].term, slipFinish = boxes[boxes.length - 1].term;

        let h = `<div class="tp-section"><div class="tp-tiles">
            <div class="tp-tile"><b>${esc(label(finish))}</b><span>estimated finish at 15 credits a term</span></div>
            <div class="tp-tile"><b>${n}</b><span>semesters left</span></div>
            <div class="tp-tile"><b>${left.toFixed(0)}</b><span>credits to go</span></div></div></div>`;

        h += `<div class="tp-section"><h3>Semester by semester</h3><div class="tl">` +
            boxes.map((b, i) => `<div class="tl-box${b.buffer ? " buffer" : ""}${i === n - 1 ? " last" : ""}">
                <b>${esc(label(b.term))}</b>
                <span>${b.buffer ? "If a retake slips" : b.cr + " credits"}</span>
                ${i === 0 && retakes.length ? `<em>Retake ${esc(retakes.map(r => r.code).join(", "))}</em>` : ""}
                ${i === n - 1 ? "<em>Graduate</em>" : ""}
              </div>`).join("") + `</div></div>`;

        if (retakes.length) {
            h += `<div class="tp-section"><h3>How your retake affects graduation</h3>` + retakes.map(r => `
                <div class="tp-item"><span class="tp-pill bad">${esc(r.code)}</span><b>${esc(r.title)}</b>
                <small>${r.grade ? "Grade " + esc(r.grade) + ". " : ""}${r.offered ? "Offered " + esc(r.offered) + ". " : ""}${r.blocks && r.blocks.length
                    ? "It holds up " + esc(r.blocks.join(", ")) + ", so retaking it next term keeps you on track."
                    : "Nothing else depends on it, so retaking it won't delay other courses."}</small></div>`).join("");
            h += slip
                ? `<div class="plan-msg bad">Retake it in ${esc(label(boxes[0].term))}. If it slips a semester, your finish could move from ${esc(label(finish))} to ${esc(label(slipFinish))}.</div>`
                : `<div class="plan-msg ok">Your retake doesn't hold up other courses, so your finish date stays ${esc(label(finish))} if you keep a full load.</div>`;
            h += `</div>`;
        } else {
            h += `<div class="tp-section"><div class="plan-msg ok">No failed courses on your transcript, so you're on pace for ${esc(label(finish))}.</div></div>`;
        }

        const goal = parseGoal(u && u.grad);
        if (goal) {
            const diff = termIndex(finish) - termIndex(goal), diffSlip = termIndex(slipFinish) - termIndex(goal);
            h += `<div class="tp-section"><h3>Your goal: ${esc(label(goal))}</h3>` + (diff <= 0
                ? `<div class="plan-msg ok">You're on pace to meet it${diffSlip > 0 ? ", but a slipped retake would put you " + diffSlip + " semester" + (diffSlip > 1 ? "s" : "") + " late" : ""}.</div>`
                : `<div class="plan-msg bad">At 15 credits a term you'd finish ${diff} semester${diff > 1 ? "s" : ""} after your goal. Summer classes or a heavier load could close the gap. Ask your advisor.</div>`) + `</div>`;
        }
        h += `<p class="tp-note">An estimate from credits and prerequisites. Your advisor and Degree Works make the final call.</p>`;
        el.innerHTML = h;
    }

    // Refresh if a new transcript is read while one of these is open.
    document.addEventListener("helpmate:transcript", () => {
        if (!panels.planner.hidden) renderPlanner();
        if (!panels.timeline.hidden) renderTimeline();
    });
})();
