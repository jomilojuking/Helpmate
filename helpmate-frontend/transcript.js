(function () {
    const panel = document.getElementById("transcriptPanel");
    const nav = document.getElementById("transcriptNav");
    const drop = document.getElementById("tpDrop");
    const fileInput = document.getElementById("tpFile");
    const fileName = document.getElementById("tpFileName");
    const paste = document.getElementById("tpPaste");
    const go = document.getElementById("tpGo");
    const err = document.getElementById("tpError");
    const results = document.getElementById("tpResults");

    let chosen = null;
    let token = null;

    const esc = s => String(s ?? "").replace(/[&<>"]/g, c =>
        ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

    function openPanel() {
        welcome.hidden = true;
        messages.hidden = true;
        panel.hidden = false;
        document.querySelectorAll(".nav-item").forEach(n => n.classList.remove("active"));
        nav.classList.add("active");
        panel.scrollIntoView({ behavior: "smooth", block: "start" });
    }

    function closePanel() {
        if (panel.hidden) return;
        panel.hidden = true;
        messages.hidden = false;
        welcome.hidden = messages.children.length > 0;
        nav.classList.remove("active");
    }

    nav.addEventListener("click", openPanel);

    // Leaving the transcript view when the student chats or starts over.
    chatForm.addEventListener("submit", closePanel, true);
    document.querySelectorAll("[data-prompt]").forEach(b =>
        b.addEventListener("click", closePanel, true));
    document.getElementById("newChat").addEventListener("click", closePanel, true);

    fileInput.addEventListener("change", e => pick(e.target.files[0]));
    document.getElementById("tpChoose").addEventListener("click", () => fileInput.click());
    drop.addEventListener("click", e => {
        if (e.target === drop || e.target.closest(".tp-drop-icon, strong, small")) fileInput.click();
    });
    // Stop the browser from opening a file that is dropped outside the box.
    ["dragover", "drop"].forEach(ev => window.addEventListener(ev, e => e.preventDefault()));
    ["dragenter", "dragover"].forEach(ev => drop.addEventListener(ev, e => {
        e.preventDefault();
        drop.classList.add("over");
    }));
    ["dragleave", "drop"].forEach(ev => drop.addEventListener(ev, e => {
        e.preventDefault();
        drop.classList.remove("over");
    }));
    drop.addEventListener("drop", e => pick(e.dataTransfer.files[0]));

    function pick(f) {
        if (!f) return;
        chosen = f;
        fileName.textContent = f.name;
    }

    function fail(msg) {
        err.textContent = msg;
        err.hidden = false;
    }

    go.addEventListener("click", async () => {
        err.hidden = true;
        const text = paste.value.trim();
        if (!chosen && !text) {
            return fail("Choose your transcript file or paste its text first.");
        }
        go.disabled = true;
        go.textContent = "Reading your transcript...";
        try {
            const body = chosen ? chosen : new Blob([text], { type: "text/plain" });
            const r = await fetch(`${API_BASE}/transcript`, { method: "POST", body });
            const data = await r.json().catch(() => ({}));
            if (r.status === 404) throw new Error("The backend doesn't have the transcript feature yet. Stop it and restart it with: uvicorn app.main:app --port 8000");
            if (!r.ok) throw new Error(typeof data.detail === "string" ? data.detail : "Something went wrong reading that file.");
            token = data.token;
            show(data);
            document.dispatchEvent(new CustomEvent("helpmate:transcript", { detail: data }));
            setConnection(true);
        } catch (e) {
            fail(e instanceof TypeError
                ? `Couldn't connect to Helpmate. Make sure the backend is running at ${API_BASE}.`
                : e.message);
        } finally {
            go.disabled = false;
            go.textContent = "Check my transcript";
        }
    });

    const pills = (rows, cls) =>
        rows.map(r => `<span class="tp-pill ${cls}">${esc(r.code)}</span>`).join("") ||
        '<span class="tp-note">None</span>';

    function show(d) {
        const a = d.analysis, c = a.credits;
        const pct = Math.min(100, Math.round(100 * c.earned / c.needed));
        let h = `<section class="tp-section"><h3>Your summary</h3><div class="tp-summary">${esc(d.summary)}</div></section>`;

        h += `<section class="tp-section"><div class="tp-tiles">
            <div class="tp-tile"><b>${c.earned.toFixed(0)} / ${c.needed}</b><span>credits earned</span><div class="tp-bar"><i style="width:${pct}%"></i></div></div>
            <div class="tp-tile"><b>~${c.semesters_left_estimate}</b><span>semesters left at 15 credits</span></div>
            <div class="tp-tile"><b>${a.courses_read}</b><span>course records read</span></div></div></section>`;

        if (a.retake.length || a.below_c.length) {
            h += `<section class="tp-section"><h3>Needs attention</h3>`;
            a.retake.forEach(r => h += `<div class="tp-item"><span class="tp-pill bad">${esc(r.code)}</span><b>${esc(r.title)}</b>
                <small>${r.grade ? "Grade " + esc(r.grade) + ": plan to retake it." : "Not completed yet."}
                ${r.offered ? " Offered: " + esc(r.offered) + "." : ""}
                ${r.blocks && r.blocks.length ? " It holds up: " + esc(r.blocks.join(", ")) + "." : ""}</small></div>`);
            a.below_c.forEach(r => h += `<div class="tp-item"><span class="tp-pill warn">${esc(r.code)}</span><b>${esc(r.title)}</b>
                <small>Grade ${esc(r.grade)} is below a C. Major courses and many prerequisites need a C or higher, so ask your advisor about repeating it.
                ${r.blocks && r.blocks.length ? " It holds up: " + esc(r.blocks.join(", ")) + "." : ""}</small></div>`);
            h += `</section>`;
        }

        h += `<section class="tp-section"><h3>Ready to take next</h3>${pills(a.ready_next, "ok")}
            <p class="tp-note">Based on the prerequisites on the official course pages. Offerings change by semester, so check the Schedule of Classes.</p></section>`;

        h += `<section class="tp-section"><h3>Degree plan, semester by semester</h3>`;
        a.semesters.forEach(s => {
            h += `<div class="tp-item"><b>${esc(s.label)}</b><div>`;
            s.courses.forEach(r => {
                const cls = r.status === "complete" ? "ok" : r.status === "in_progress" ? "warn" : (r.status === "not_taken" ? "" : "bad");
                const tag = r.status === "complete" ? " " + esc(r.grade) : r.status === "in_progress" ? " in progress" : "";
                h += `<span class="tp-pill ${cls}">${esc(r.code)}${tag}</span>`;
            });
            h += `</div><small>${esc(s.other.join(" · "))}</small>`;
            s.courses.filter(r => r.status !== "complete" && r.status !== "in_progress").forEach(r => {
                if (r.needs_permission) h += `<small>${esc(r.code)}: ${esc(r.prereq_text)}</small>`;
                else if (r.missing && r.missing.length) h += `<small>${esc(r.code)}: your transcript does not yet show ${esc(r.missing.join(", "))}${r.permission ? " (the course page also allows departmental permission)" : ""}.</small>`;
                if (r.term_note) h += `<small>${esc(r.code)}: the prerequisite depends on the term you started, so ask your advisor which applies to you.</small>`;
            });
            h += `</div>`;
        });
        h += `</section>`;

        h += `<section class="tp-section"><h3>Electives</h3>`;
        Object.entries(a.electives).forEach(([g, e]) => {
            h += `<div class="tp-item"><b>Group ${g}</b>: ${e.done.length} of ${e.need} done
                <small>${e.done.length ? "Done: " + esc(e.done.join(", ")) + ". " : ""}${e.done.length < e.need ? "Options: " + esc(e.options.join(", ")) + (e.also ? ", or " + esc(e.also) : "") : ""}</small></div>`;
        });
        h += `<p class="tp-note">General Education requirements can't be verified from course codes alone. Check them in Degree Works.${a.other_courses.length ? " Other courses we saw: " + esc(a.other_courses.join(", ")) + "." : ""}</p></section>`;

        h += `<section class="tp-section"><details><summary>Check that we read your transcript correctly</summary>
            <table><tr><th>Course</th><th>Title</th><th>Term</th><th>Credits</th><th>Grade</th></tr>
            ${a.attempts.map(t => `<tr><td>${esc(t.code)}</td><td>${esc(t.title)}</td><td>${esc(t.term)}</td><td>${esc(t.credits)}</td><td>${esc(t.grade)}</td></tr>`).join("")}
            </table><p class="tp-note">If a course or grade is wrong or missing, tell your advisor and double check the file you uploaded.</p></details></section>`;

        h += `<section class="tp-section"><h3>Ask a follow-up</h3><div class="tp-ask">
            <input type="text" id="tpQ" placeholder="For example: if I retake COSC 220, when can I take COSC 354?">
            <button class="tp-button" id="tpAsk" type="button" style="margin-top:0">Ask</button></div>
            <div class="tp-answer" id="tpAns"></div></section>
            <p class="tp-note">A planning aid, not an official audit. It uses the 2026-2028 catalog sequence, so if you started under an older catalog your requirements may differ. Confirm important decisions with your advisor and Degree Works.</p>`;

        results.innerHTML = h;
        document.getElementById("tpAsk").onclick = ask;
        document.getElementById("tpQ").onkeydown = e => { if (e.key === "Enter") ask(); };
        if (!window.__tpRestoring) results.scrollIntoView({ behavior: "smooth", block: "start" });
    }

    // Lets the profile code show a saved result again after login.
    window.helpmateShowTranscript = d => { token = null; show(d); };

    async function ask() {
        const q = document.getElementById("tpQ").value.trim();
        if (!q) return;
        const btn = document.getElementById("tpAsk");
        const ans = document.getElementById("tpAns");
        btn.disabled = true;
        ans.textContent = "Helpmate is thinking...";
        try {
            const r = await fetch(`${API_BASE}/transcript/ask`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ token, question: q })
            });
            const d = await r.json();
            if (!r.ok) throw new Error("That saved result has expired. Upload your transcript again to ask follow-up questions.");
            ans.innerHTML = esc(d.answer) + (d.sources && d.sources.length
                ? `<div class="source-list">${d.sources.map(s =>
                    `<a class="source-link" href="${esc(s.url)}" target="_blank" rel="noopener noreferrer">${esc(s.title)}</a>`).join("")}</div>`
                : "");
        } catch (e) {
            ans.textContent = e.message;
        } finally {
            btn.disabled = false;
        }
    }
})();
