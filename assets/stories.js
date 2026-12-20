/* Member stories ("Share your story"), plus the moderators' stories queue.
   Talks to Supabase (config in assets/forum-config.js; table from supabase/cinema_stories_schema.sql).
   Until the member database is connected, the Share your story form stays a demonstration (assets/app.js).
   A story is never shown on the site from here: a moderator accepts it, an editor publishes accepted memories
   with tools/import_member_stories.py, and the moderator marks them published.
   All text from the database is inserted with textContent, never as HTML. */
(function () {
  "use strict";
  var cfg = window.FCA_FORUM || {};
  var root = document.querySelector("[data-stories]");
  if (!root) return;
  var mode = root.getAttribute("data-stories");
  var live = !!(cfg.url && cfg.anonKey && window.supabase);

  var KIND = { memory: "Memory", identify: "Help identify a cinema", material: "Offer of material" };
  var MATERIAL = { photo: "photographs or slides", print: "programmes, posters, tickets or advertisements", docs: "letters, staff records or papers", equip: "equipment or film" };
  var RIGHTS = { mine: "Member made it", family: "Family's, can ask", unsure: "Owner not known", na: "Memory only" };
  var CREDIT = { name: "Credit by display name", initials: "Credit by initials", anon: "No public credit" };
  var STATUS = { pending: "Waiting for review", accepted: "Accepted: it will appear on the site at the next update", declined: "Declined",
                 needs_info: "More information needed", published: "Published on the site", withdrawn: "Withdrawn" };
  var PAGE = { record: "cinemas/", archive: "archive/", lead: "leads/" };

  function el(tag, attrs, kids) {
    var n = document.createElement(tag);
    if (attrs) Object.keys(attrs).forEach(function (k) {
      if (k === "text") n.textContent = attrs[k];
      else if (k === "class") n.className = attrs[k];
      else if (k.slice(0, 2) === "on") n.addEventListener(k.slice(2), attrs[k]);
      else if (attrs[k] !== null && attrs[k] !== undefined && attrs[k] !== false) n.setAttribute(k, attrs[k] === true ? "" : attrs[k]);
    });
    (kids || []).forEach(function (c) { if (c) n.appendChild(typeof c === "string" ? document.createTextNode(c) : c); });
    return n;
  }
  function when(iso) {
    try { return new Date(iso).toLocaleDateString("en-AU", { day: "numeric", month: "short", year: "numeric" }); } catch (e) { return iso; }
  }
  function say(box, text, kind) {
    box.hidden = false; box.className = "notice " + (kind === "error" ? "n-alert" : kind === "ok" ? "n-ok" : "n-info");
    box.textContent = text;
  }
  function initials(name) {
    return String(name || "").split(/\s+/).filter(Boolean).map(function (w) { return w[0].toUpperCase() + "."; }).join(" ");
  }
  // A cinema page link or id pasted by a moderator: ".../leads/fca-vic-0457.html" or "lead:fca-vic-0457"
  function parseTarget(s) {
    s = String(s || "").trim();
    var m = s.match(/(cinemas|archive|leads)\/([a-z0-9-]{2,60})(?:\.html)?/) || s.match(/^(record|archive|lead):([a-z0-9-]{2,60})$/);
    if (!m) return null;
    return { type: { cinemas: "record", leads: "lead" }[m[1]] || m[1], id: m[2] };
  }

  // ------------------------------------------------------------ not connected yet
  if (!live) {
    if (mode === "moderation") { var off = root.querySelector("[data-forum-off]"); if (off) off.hidden = false; }
    return;  // Share your story stays the demonstration form
  }
  var sb = window.supabase.createClient(cfg.url, cfg.anonKey);
  var me = { user: null, profile: null };
  var authBox = root.querySelector("[data-auth]");

  async function loadMe() {
    var s = await sb.auth.getSession();
    me.user = s.data.session ? s.data.session.user : null;
    me.profile = null;
    if (me.user) { var p = await sb.rpc("my_profile").maybeSingle(); me.profile = p.data || null; }
    renderAuth();
    root.querySelectorAll("[data-needs-member]").forEach(function (n) { n.hidden = !me.profile; });
  }
  function suspended() { return me.profile && me.profile.suspended_until && new Date(me.profile.suspended_until) > new Date(); }
  function renderAuth() {
    if (!authBox) return;
    authBox.textContent = "";
    var msg = el("p", { class: "notice", hidden: true, role: "status" });
    if (!me.user) {
      var email = el("input", { type: "email", id: "st-email", required: true, autocomplete: "email" });
      authBox.appendChild(el("form", { class: "stack", onsubmit: async function (e) {
        e.preventDefault();
        var r = await sb.auth.signInWithOtp({ email: email.value.trim(), options: { emailRedirectTo: location.href.split("#")[0] } });
        if (r.error) say(msg, "We couldn't send the link: " + r.error.message, "error");
        else say(msg, "Check your email for a sign-in link. It works once and expires after an hour.", "ok");
      } }, [
        el("h2", { class: "cc-h2", text: mode === "moderation" ? "Sign in to review stories" : "Sign in to send your story" }),
        el("p", { class: "cc-muted", text: "Stories need a free member account, so we can thank you and ask follow-up questions. We email you a sign-in link; there's no password. Your email is never shown." }),
        el("div", { class: "field" }, [el("label", { for: "st-email", text: "Email address" }), email]),
        el("div", { class: "btn-row" }, [el("button", { type: "submit", class: "btn btn-primary", text: "Email me a sign-in link" })]), msg]));
      return;
    }
    if (!me.profile) {
      authBox.appendChild(el("div", { class: "stack" }, [
        el("h2", { class: "cc-h2", text: "One more step" }),
        el("p", { text: "Create your member profile (a display name and the community guidelines), then come back to this page." }),
        el("div", { class: "btn-row" }, [el("a", { class: "btn btn-primary", href: "forums.html", text: "Create my profile" }),
          el("button", { type: "button", class: "btn btn-secondary", text: "Sign out", onclick: signOut })])]));
      return;
    }
    if (suspended()) {
      authBox.appendChild(el("p", { text: "Your account is paused until " + when(me.profile.suspended_until) + ", so you can't send stories for now." }));
      return;
    }
    var bits = [el("span", {}, ["Signed in as ", el("strong", { text: me.profile.display_name })])];
    if (me.profile.role !== "member" && mode !== "moderation") bits.push(el("a", { href: "moderation.html#stories", text: "Review stories" }));
    bits.push(el("button", { type: "button", class: "btn btn-secondary", text: "Sign out", onclick: signOut }));
    authBox.appendChild(el("div", { class: "fm-whoami" }, bits));
  }
  async function signOut() { await sb.auth.signOut(); await loadMe(); refresh(); }

  // ------------------------------------------------------------ Share your story (member form)
  function setupForm() {
    var form = root.querySelector("[data-share-form]"); if (!form) return;
    // The form is live: swap the demonstration wording and fields for the real ones.
    var demo = form.querySelector("[data-demo-note]");
    if (demo) { demo.className = "notice n-info"; demo.textContent = ""; demo.appendChild(el("p", { class: "notice-title", text: "How your story is used" }));
      demo.appendChild(el("p", { text: "Your story goes to a volunteer moderator first. Nothing appears on the website until it has been checked, and you can withdraw it at any time." })); }
    root.querySelectorAll("[data-demo-only]").forEach(function (n) { n.hidden = true; });
    root.querySelectorAll("[data-live-only]").forEach(function (n) { n.hidden = false; });
    var sendBtn = form.querySelector("button[type=submit] span"); if (sendBtn) sendBtn.textContent = "Send my story";
    var msg = form.querySelector("[data-st-msg]");
    var q = new URLSearchParams(location.search);
    form.addEventListener("fca:share", async function (e) {
      e.preventDefault();  // stop the demonstration preview
      var d = e.detail;
      if (!me.profile) { say(msg, "Please sign in first (see the panel beside the form). Your story is still here.", "error"); if (authBox) authBox.scrollIntoView({ block: "center" }); return; }
      if (suspended()) { say(msg, "Your account is paused, so stories can't be sent for now.", "error"); return; }
      var own = form.elements.own_words;
      if (!own || !own.checked) { say(msg, "Please confirm the story is in your own words and doesn't include anyone's private details.", "error"); if (own) own.focus(); return; }
      var target = { type: null, id: null, name: null };
      if (d.cinemaId) target = { type: "record", id: d.cinemaId, name: d.cinemaName };
      else {
        ["lead", "archive"].forEach(function (k) { var v = q.get(k); if (!target.id && v && /^[a-z0-9-]{2,60}$/.test(v)) target = { type: k, id: v, name: (q.get("place") || "").slice(0, 160) || null }; });
      }
      var row = { kind: d.kind, target_type: target.type, target_id: target.id, target_name: target.name,
        place: d.place || null, when_text: d.when || null, story: d.story, materials: d.kind === "material" ? d.materials : [],
        rights: d.rights, credit: d.credit, own_words: true };
      var btn = form.querySelector("button[type=submit]"); btn.disabled = true;
      var res = await sb.from("cinema_stories").insert(row).select("id").single();
      btn.disabled = false;
      if (res.error) { say(msg, "We couldn't send it: " + res.error.message, "error"); return; }
      form.reset();
      say(msg, "Thank you. Your story is with our moderators. You'll see what happens to it under \"Your stories\".", "ok");
      msg.focus && msg.focus();
      renderMine();
    });
  }
  async function renderMine() {
    var box = root.querySelector("[data-st-mine]"); if (!box || !me.profile) return;
    var r = await sb.from("cinema_stories").select("id, kind, target_name, place, status, review_note, created_at")
      .eq("author_id", me.user.id).order("created_at", { ascending: false }).limit(50);
    box.textContent = "";
    if (r.error) { box.textContent = "Your stories couldn't be loaded."; return; }
    if (!r.data.length) { box.appendChild(el("p", { class: "cc-muted", text: "You haven't sent any stories yet." })); return; }
    box.appendChild(el("ul", { class: "stack", style: "gap:.75rem;list-style:none;padding:0" }, r.data.map(function (x) {
      var kids = [el("strong", { text: x.target_name || x.place || "A cinema" }), " · " + KIND[x.kind], el("br"),
        el("span", { class: "cc-muted", text: "Sent " + when(x.created_at) + " · " + STATUS[x.status] })];
      if (x.review_note) kids.push(el("br"), el("span", { text: "Moderator's note: " + x.review_note }));
      if (x.status !== "withdrawn" && x.status !== "declined") kids.push(el("br"), el("button", { type: "button", class: "btn btn-secondary",
        text: x.status === "published" ? "Take it off the site" : "Withdraw", onclick: async function () {
          if (!window.confirm(x.status === "published" ? "Take this story off the website? It is removed at the next site update." : "Withdraw this story?")) return;
          await sb.from("cinema_stories").update({ status: "withdrawn" }).eq("id", x.id); renderMine(); } }));
      return el("li", { class: "panel" }, kids);
    })));
  }

  // ------------------------------------------------------------ moderators' stories queue
  async function renderQueue() {
    var box = root.querySelector("[data-st-queue]"); if (!box) return;
    box.textContent = "";
    if (!me.profile || me.profile.role === "member") { box.appendChild(el("p", { class: "cc-muted", text: "Sign in as a moderator to review member stories." })); return; }
    var filter = root.querySelector("[data-st-filter]");
    var st = filter ? filter.value : "pending";
    var query = sb.from("cinema_stories").select("*, author:profiles!cinema_stories_author_id_fkey(display_name)");
    query = st === "removal" ? query.eq("status", "withdrawn").not("published_at", "is", null) : query.eq("status", st);
    var r = await query.order("created_at").limit(200);
    if (r.error) { box.textContent = "The stories couldn't be loaded: " + r.error.message; return; }
    if (!r.data.length) { box.appendChild(el("p", { class: "cc-muted", text: "Nothing here." })); return; }
    r.data.forEach(function (x) { box.appendChild(card(x, st)); });
  }
  function card(x, st) {
    var alertBox = el("p", { class: "cc-muted", role: "status" });
    var note = el("textarea", { rows: "2", maxlength: "1000", id: "stn-" + x.id }); note.value = x.review_note || "";
    var pub = el("textarea", { rows: "6", maxlength: "4000", id: "stp-" + x.id }); pub.value = x.public_text || x.story;
    var tgt = el("input", { type: "text", id: "stt-" + x.id, placeholder: "Paste the cinema page link, e.g. https://filmcinemas.au/leads/fca-vic-0457.html", autocomplete: "off" });
    if (x.target_id) tgt.value = x.target_type + ":" + x.target_id;
    var link = x.target_id ? el("a", { href: PAGE[x.target_type] + x.target_id + ".html", text: x.target_name || x.target_id }) : null;
    var name = x.author ? x.author.display_name : "a member";
    function act(status) { return async function () {
      var patch = { review_note: note.value.trim() || null };
      if (status) patch.status = status;
      if (x.kind === "memory") {
        var t = pub.value.trim();
        if (t.length < 20) { alertBox.textContent = "The text to publish needs at least 20 characters."; return; }
        patch.public_text = t === x.story ? null : t;
      }
      var tv = tgt.value.trim();
      if (tv) { var p = parseTarget(tv); if (!p) { alertBox.textContent = "That doesn't look like a cinema page link."; tgt.focus(); return; }
        if (p.id !== x.target_id || p.type !== x.target_type) { patch.target_type = p.type; patch.target_id = p.id; patch.target_name = x.target_name || x.place || p.id; } }
      if (status === "accepted" && x.kind === "memory" && !tv) { alertBox.textContent = "Attach the story to a cinema page before accepting it, so it can be published there."; tgt.focus(); return; }
      var u = await sb.from("cinema_stories").update(patch).eq("id", x.id);
      if (u.error) alertBox.textContent = u.error.message; else renderQueue(); }; }
    var closed = st === "removal" || st === "published" || st === "declined";
    var buttons = st === "removal" ? [el("p", { text: "The member asked for this to be taken off the site. Download removals for the editor; it goes at the next publish." })]
      : [el("button", { type: "button", class: "btn btn-primary", text: st === "accepted" ? "Save changes" : "Accept", onclick: act(st === "accepted" ? null : "accepted") }),
         el("button", { type: "button", class: "btn btn-secondary", text: "Needs more information", onclick: act("needs_info") }),
         el("button", { type: "button", class: "btn btn-secondary", text: "Decline", onclick: act("declined") }),
         st === "accepted" ? el("button", { type: "button", class: "btn btn-secondary", text: "Mark published", onclick: act("published") }) : null];
    return el("article", { class: "panel stack", style: "gap:.5rem" }, [
      el("h3", { class: "cc-h2" }, [KIND[x.kind] + ": ", link || (x.place || "place not given")]),
      el("p", { class: "cc-muted", text: "From " + name + " · " + when(x.created_at) + (x.when_text ? " · about " + x.when_text : "") + " · " + CREDIT[x.credit] +
        (x.kind === "material" ? " · " + RIGHTS[x.rights] : "") }),
      x.place && link ? el("p", { text: "Place in the member's words: " + x.place }) : null,
      x.materials && x.materials.length ? el("p", { text: "Material offered: " + x.materials.map(function (m) { return MATERIAL[m]; }).join("; ") }) : null,
      el("p", { class: "cc-muted", text: "The member's words (never changed):" }),
      el("blockquote", { style: "white-space:pre-wrap;margin:0", text: x.story }),
      x.kind === "memory" && !closed ? el("div", { class: "field" }, [el("label", { for: "stp-" + x.id, text: "Text to publish (edit to cut living people's names to initials, addresses or anything private)" }), pub]) : null,
      x.kind === "memory" && closed && x.public_text ? el("p", { text: "Published text was edited by a moderator." }) : null,
      !closed ? el("div", { class: "field" }, [el("label", { for: "stt-" + x.id, text: "Cinema page it belongs to" }), tgt]) : null,
      !closed ? el("div", { class: "field" }, [el("label", { for: "stn-" + x.id, text: "Note to the member (they can see this)" }), note]) : null,
      el("div", { class: "btn-row" }, buttons), alertBox]);
  }
  // Editors download accepted stories, and removal requests, for tools/import_member_stories.py.
  async function download() {
    var a1 = await sb.from("cinema_stories").select("*, author:profiles!cinema_stories_author_id_fkey(display_name)").in("status", ["accepted", "published"]).order("created_at");
    var a2 = await sb.from("cinema_stories").select("id").eq("status", "withdrawn").not("published_at", "is", null);
    if (a1.error || a2.error) { window.alert("The stories couldn't be downloaded: " + (a1.error || a2.error).message); return; }
    var out = {
      exported: new Date().toISOString(),
      stories: a1.data.map(function (x) {
        var n = x.author ? x.author.display_name : null;
        return { id: x.id, status: x.status, kind: x.kind, target_type: x.target_type, target_id: x.target_id, target_name: x.target_name, place: x.place,
          when_text: x.when_text, text: x.public_text || x.story, materials: x.materials, rights: x.rights,
          credit: x.credit === "name" ? n : x.credit === "initials" ? initials(n) : null, created_at: x.created_at };
      }),
      remove: a2.data.map(function (x) { return x.id; })
    };
    var a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([JSON.stringify(out, null, 1)], { type: "application/json" }));
    a.download = "member-stories-" + new Date().toISOString().slice(0, 10) + ".json";
    document.body.appendChild(a); a.click(); a.remove();
  }

  function refresh() {
    if (mode === "form") renderMine();
    if (mode === "moderation") renderQueue();
  }
  if (mode === "form") setupForm();
  if (mode === "moderation") {
    var f = root.querySelector("[data-st-filter]"); if (f) f.addEventListener("change", renderQueue);
    var d = root.querySelector("[data-st-download]"); if (d) d.addEventListener("click", download);
  }
  loadMe().then(refresh);
  sb.auth.onAuthStateChange(function () { loadMe().then(refresh); });
})();
