(function () {
    // Demo-only accounts: everything lives in this browser's localStorage.
    const USERS = "helpmate_users";
    const CURRENT = "helpmate_current_user";

    const $ = id => document.getElementById(id);
    const authScreen = $("authScreen");
    const profilePanel = $("profilePanel");
    const transcriptPanel = $("transcriptPanel");
    const profileNav = $("profileNav");
    let mode = "login";

    const load = (k, d) => { try { return JSON.parse(localStorage.getItem(k)) ?? d; } catch { return d; } };
    const save = (k, v) => localStorage.setItem(k, JSON.stringify(v));
    const users = () => load(USERS, {});
    const me = () => { const e = localStorage.getItem(CURRENT); return e ? users()[e] : null; };

    async function hash(text) {
        if (!window.crypto?.subtle) return btoa(text);
        const buf = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(text));
        return Array.from(new Uint8Array(buf)).map(b => b.toString(16).padStart(2, "0")).join("");
    }

    function setMode(m) {
        mode = m;
        const signup = m === "signup";
        $("authTitle").textContent = signup ? "Create your account" : "Welcome back";
        $("authSub").textContent = signup ? "Save your profile and transcript results." : "Log in to pick up where you left off.";
        $("authNameRow").hidden = !signup;
        $("authSubmit").textContent = signup ? "Create account" : "Log in";
        $("authSwitchText").textContent = signup ? "Already have an account?" : "New to Helpmate?";
        $("authSwitch").textContent = signup ? "Log in" : "Create an account";
        $("authPass").autocomplete = signup ? "new-password" : "current-password";
        $("authError").hidden = true;
    }
    $("authSwitch").addEventListener("click", () => setMode(mode === "login" ? "signup" : "login"));

    function authFail(msg) { $("authError").textContent = msg; $("authError").hidden = false; }

    $("authForm").addEventListener("submit", async e => {
        e.preventDefault();
        $("authError").hidden = true;
        const email = $("authEmail").value.trim().toLowerCase();
        const pass = $("authPass").value;
        const all = users();
        if (mode === "signup") {
            const name = $("authName").value.trim();
            if (!name) return authFail("Please enter your name.");
            if (pass.length < 6) return authFail("Use a password with at least 6 characters.");
            if (all[email]) return authFail("That email already has an account. Try logging in.");
            all[email] = { email, name, pass: await hash(pass), major: "Computer Science",
                           catalog: "2026-2028", grad: "", courses: "", intl: false };
            save(USERS, all);
        } else {
            const u = all[email];
            if (!u || u.pass !== await hash(pass)) return authFail("Email or password is incorrect.");
        }
        localStorage.setItem(CURRENT, email);
        $("authForm").reset();
        enter();
    });

    function showPanelOnly(panel) {
        welcome.hidden = true;
        messages.hidden = true;
        transcriptPanel.hidden = panel !== transcriptPanel;
        profilePanel.hidden = panel !== profilePanel;
    }

    function fillProfile(u) {
        $("pfName").value = u.name;
        $("pfEmail").value = u.email;
        $("pfMajor").value = u.major || "";
        $("pfCatalog").value = u.catalog || "2026-2028";
        $("pfGrad").value = u.grad || "";
        $("pfCourses").value = u.courses || "";
        $("pfIntl").checked = !!u.intl;
        $("pfSaved").hidden = true;
    }

    profileNav.addEventListener("click", () => {
        const u = me(); if (!u) return;
        fillProfile(u);
        showPanelOnly(profilePanel);
        document.querySelectorAll(".nav-item").forEach(n => n.classList.remove("active"));
        profileNav.classList.add("active");
    });

    // Leaving the profile view when the student chats, starts over or opens the transcript tool.
    function closeProfile() {
        if (profilePanel.hidden) return;
        profilePanel.hidden = true;
        messages.hidden = false;
        welcome.hidden = messages.children.length > 0;
        profileNav.classList.remove("active");
    }
    chatForm.addEventListener("submit", closeProfile, true);
    document.querySelectorAll("[data-prompt]").forEach(b => b.addEventListener("click", closeProfile, true));
    $("newChat").addEventListener("click", closeProfile, true);
    $("transcriptNav").addEventListener("click", () => { profilePanel.hidden = true; profileNav.classList.remove("active"); }, true);

    $("profileForm").addEventListener("submit", e => {
        e.preventDefault();
        const all = users(), u = me(); if (!u) return;
        Object.assign(all[u.email], {
            name: $("pfName").value.trim() || u.name,
            major: $("pfMajor").value.trim(),
            catalog: $("pfCatalog").value,
            grad: $("pfGrad").value.trim(),
            courses: $("pfCourses").value.trim(),
            intl: $("pfIntl").checked
        });
        save(USERS, all);
        renderUser();
        $("pfSaved").hidden = false;
    });

    function renderUser() {
        const u = me(); if (!u) return;
        const first = u.name.split(" ")[0];
        $("userName").textContent = u.name;
        $("userAvatar").textContent = first[0].toUpperCase();
        $("userChip").hidden = false;
        const h1 = welcome.querySelector("h1");
        if (h1 && h1.firstChild) h1.firstChild.textContent = `Hi ${first}! What can`;
    }

    // Remember the latest transcript result for each account.
    document.addEventListener("helpmate:transcript", e => {
        const u = me(); if (u) localStorage.setItem("helpmate_tx_" + u.email, JSON.stringify(e.detail));
    });
    function restoreTranscript() {
        const u = me(); if (!u) return;
        $("tpResults").innerHTML = "";
        const saved = load("helpmate_tx_" + u.email, null);
        if (saved && window.helpmateShowTranscript) {
            window.__tpRestoring = true;
            window.helpmateShowTranscript(saved);
            window.__tpRestoring = false;
        }
    }

    // A short description of the student that is sent with each chat message.
    window.helpmateProfileContext = function () {
        const u = me(); if (!u) return undefined;
        const L = [`Name: ${u.name}`, `Major: ${u.major || "Computer Science"} (catalog ${u.catalog || "unknown"})`];
        if (u.grad) L.push(`Expected graduation: ${u.grad}`);
        if (u.courses) L.push(`Currently taking: ${u.courses}`);
        if (u.intl) L.push("International student (F-1): yes");
        const saved = load("helpmate_tx_" + u.email, null);
        const a = saved && saved.analysis;
        if (a) {
            const c = a.credits;
            L.push(`Transcript: ${c.earned} of ${c.needed} credits earned, about ${c.semesters_left_estimate} semesters left.`);
            const done = (a.complete || []).map(r => `${r.code} (${r.grade})`);
            if (done.length) L.push("Completed: " + done.join(", "));
            if ((a.in_progress || []).length) L.push("In progress: " + a.in_progress.map(r => r.code).join(", "));
            if ((a.retake || []).length) L.push("Must retake: " + a.retake.map(r => `${r.code}${r.grade ? " (grade " + r.grade + ")" : ""}${r.blocks && r.blocks.length ? ", holds up " + r.blocks.join("/") : ""}`).join("; "));
            if ((a.below_c || []).length) L.push("Below a C: " + a.below_c.map(r => `${r.code} (${r.grade})`).join(", "));
            if ((a.ready_next || []).length) L.push("Ready to take next: " + a.ready_next.map(r => r.code).join(", "));
        }
        return L.join("\n").slice(0, 3800);
    };

    function enter() {
        authScreen.hidden = true;
        renderUser();
        restoreTranscript();
        messages.replaceChildren();
        profilePanel.hidden = true;
        transcriptPanel.hidden = true;
        messages.hidden = false;
        welcome.hidden = false;
    }

    $("logoutBtn").addEventListener("click", () => {
        localStorage.removeItem(CURRENT);
        sessionStorage.removeItem("helpmate_session_id");
        $("userChip").hidden = true;
        setMode("login");
        authScreen.hidden = false;
    });

    if (me()) enter(); else { setMode("login"); authScreen.hidden = false; }
})();
