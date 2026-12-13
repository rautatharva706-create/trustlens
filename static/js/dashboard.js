/* TrustLens dashboard. All dynamic text uses textContent (never innerHTML). */
(function () {
  "use strict";
  var PRESETS = {
    positive: ["Cloud Platform", "general", "The new cloud release is super fast, reliable, and smooth!"],
    critical: ["Payments API", "payments", "Checkout service crash and severe latency error on payment API!"],
    xss: ["Login Portal", "login", "<script>alert('hacked')</script> Terrible bug in login!"],
    spam: ["Promo Widget", "other", "Buy now! Click here http://promo-bot.test for free money!"]
  };
  var pollMs = parseInt(document.body.getAttribute("data-poll-ms"), 10) || 3000;
  var $ = function (id) { return document.getElementById(id); };
  var courseNodes = {};
  var pipelineNodes = {};
  var activeFilter = "ALL";
  var healthState = "checking";
  var previewTimer = null;
  var previewController = null;

  function el(tag, cls, text) {
    var n = document.createElement(tag);
    if (cls) { n.className = cls; }
    if (text !== undefined && text !== null) { n.textContent = String(text); }
    return n;
  }
  function clear(n) { while (n.firstChild) { n.removeChild(n.firstChild); } }
  function fmtUptime(s) {
    var h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60);
    return (h ? h + "h " : "") + m + "m " + (s % 60) + "s";
  }

  /* ---------- Tab navigation ---------- */
  function activateTab(tabId) {
    document.querySelectorAll("[data-tab]").forEach(function (btn) {
      var active = btn.getAttribute("data-tab") === tabId;
      btn.classList.toggle("active", active);
      btn.setAttribute("aria-selected", active ? "true" : "false");
    });
    document.querySelectorAll("[data-tab-panel]").forEach(function (panel) {
      panel.classList.toggle("active", panel.getAttribute("data-tab-panel") === tabId);
    });
  }
  document.querySelectorAll("[data-tab]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      var tabId = btn.getAttribute("data-tab");
      activateTab(tabId);
      if (tabId === "tab-git") {
        api("GET", "/api/git?active=1&refresh=1", null, true).then(function (r) {
          if (r.status === 200) { renderGit(r.json.data); }
        });
      }
    });
  });
  document.querySelectorAll("[data-jump-tab]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      activateTab(btn.getAttribute("data-jump-tab"));
      window.scrollTo({ top: 0, behavior: "smooth" });
    });
  });

  function jumpToTarget(targetId) {
    var target = $(targetId);
    if (!target) { return; }
    var tabPanel = target.closest ? target.closest("[data-tab-panel]") : null;
    if (tabPanel) {
      activateTab(tabPanel.getAttribute("data-tab-panel"));
    }
    target.scrollIntoView({ behavior: "smooth", block: "start" });
    target.classList.add("flash");
    setTimeout(function () { target.classList.remove("flash"); }, 1800);
  }

  /* ---------- API wrapper + API Inspector ---------- */
  function api(method, path, body, forceInspect) {
    var started = performance.now();
    var opts = { method: method, headers: {} };
    if (body) { opts.headers["Content-Type"] = "application/json"; opts.body = JSON.stringify(body); }
    return fetch(path, opts).then(function (res) {
      return res.json().then(function (json) {
        var ms = Math.round(performance.now() - started);
        var isPoll = path.indexOf("/api/metrics") === 0 || path.indexOf("/api/logs") === 0 ||
          path.indexOf("/api/concepts") === 0;
        if (forceInspect || !isPoll) {
          showInspector(method, path, res.status, ms, body, json);
        }
        return { status: res.status, json: json, ms: ms };
      });
    });
  }
  function showInspector(method, path, status, ms, body, json) {
    var head = $("api-head");
    clear(head);
    head.appendChild(el("span", "badge b-neutral", method));
    head.appendChild(document.createTextNode(" " + path + "  "));
    head.appendChild(el("span", "badge " + (status < 400 ? "b-positive" : "b-negative"), "HTTP " + status));
    head.appendChild(document.createTextNode("  (" + ms + " ms round trip)"));
    $("api-req").textContent = body ? JSON.stringify(body, null, 2) : "(no request body)";
    var text = JSON.stringify(json, null, 2);
    $("api-res").textContent = text.length > 6000 ? text.slice(0, 6000) + "\n... truncated" : text;
  }

  /* ---------- KPI + golden signals + XSS Shield ---------- */
  function kpi(label, value, cls) {
    var d = el("div", "kpi " + (cls || ""));
    d.appendChild(el("div", "v", value));
    d.appendChild(el("div", "l", label));
    return d;
  }
  function renderMetrics(m) {
    var k = m.kpis, main = $("kpi-main"), extra = $("kpi-extra");
    clear(main); clear(extra);
    main.appendChild(kpi("Reviews & API Calls", k.total_requests));
    main.appendChild(kpi("Avg Response Speed (ms)", k.avg_latency_ms));
    main.appendChild(kpi("Critical Outages (P1)", k.p1_incidents, "red"));
    main.appendChild(kpi("Threats Blocked (P2)", k.threats_blocked, "amber"));

    extra.appendChild(kpi("Positive reviews", k.positive, "green"));
    extra.appendChild(kpi("Negative reviews", k.negative, "red"));
    extra.appendChild(kpi("Spam blocked", k.spam_blocked, "amber"));
    extra.appendChild(kpi("XSS sanitized", k.xss_sanitized, "amber"));
    extra.appendChild(kpi("SQLi detected", k.sqli_detected, "amber"));
    extra.appendChild(kpi("Error rate (%)", k.error_rate_pct));

    var sig = $("signals");
    clear(sig);
    ["latency", "traffic", "errors", "saturation"].forEach(function (name) {
      var s = m.golden_signals[name], d = el("div", "signal");
      var b = el("b", null, name.charAt(0).toUpperCase() + name.slice(1) + ": " + s.value + " " + s.unit);
      d.appendChild(b);
      d.appendChild(el("div", null, s.meaning));
      sig.appendChild(d);
    });

    healthState = m.status;
    var pill = $("pill-status");
    pill.textContent = "System: " + m.status;
    pill.className = "pill " + (m.status === "UP" ? "up" : "down");
    var engHealth = $("eng-health-pill");
    if (engHealth) {
      engHealth.textContent = "Health: " + m.status;
      engHealth.className = "pill " + (m.status === "UP" ? "up" : "down");
    }
    $("pill-uptime").textContent = "Uptime: " + fmtUptime(m.uptime_seconds);

    var stats = $("shield-stats");
    clear(stats);
    stats.appendChild(el("span", null, "Detected: " + k.security_detected));
    stats.appendChild(el("span", null, "Neutralized: " + k.security_neutralized));
    stats.appendChild(el("span", null, "XSS: " + k.xss_sanitized));
    stats.appendChild(el("span", null, "SQLi: " + k.sqli_detected));
    stats.appendChild(el("span", null, "Bad URLs: " + k.suspicious_urls));
  }

  function updateShieldCard(result) {
    var shield = $("xss-shield"), badgeEl = $("shield-badge"), rep = $("shield-report");
    var sec = result.security;
    clear(rep);
    if (sec.threat_detected) {
      shield.className = "shield alert";
      badgeEl.className = "badge b-spam";
      badgeEl.textContent = "THREAT NEUTRALIZED (C13)";
      rep.appendChild(el("small", null, "Caught & neutralized: " + sec.findings.map(function (f) {
        return f.type + ":" + f.rule;
      }).join(", ")));
      rep.appendChild(document.createTextNode("Safe HTML-escaped text: " + result.sanitized_review));
    } else {
      shield.className = "shield";
      badgeEl.className = "badge b-clean";
      badgeEl.textContent = "ARMED · CLEAN INPUT";
      rep.appendChild(el("small", null, "Security Scan Passed (Course 13)"));
      rep.appendChild(document.createTextNode("No script or SQL injection found. Safe text: " + result.sanitized_review));
    }
  }

  /* ---------- review rendering ---------- */
  function badge(cls, text) { return el("span", "badge " + cls, text); }
  function sentimentClass(s) {
    return s === "POSITIVE" ? "b-positive" : s === "NEGATIVE" ? "b-negative" :
      s === "NEUTRAL" ? "b-neutral" : "b-spam";
  }
  function chips(list, cls) {
    var wrap = el("div", "chips");
    list.forEach(function (w) { wrap.appendChild(el("span", "chip " + cls, w)); });
    return wrap;
  }
  function box(label, text) {
    var b = el("div", "box");
    b.appendChild(el("small", null, label));
    b.appendChild(document.createTextNode(text));
    return b;
  }
  function reviewCard(r) {
    var card = el("article", "review " + r.priority.toLowerCase());
    var top = el("div", "row");
    top.appendChild(el("strong", null, r.product_name));
    top.appendChild(el("span", "chip", r.category || "general"));
    top.appendChild(badge(sentimentClass(r.sentiment), r.sentiment));
    top.appendChild(badge("b-" + r.priority.toLowerCase(), r.priority + " · " + r.priority_label));
    if (r.analysis_mode) {
      var isLiveAi = r.ai_status && r.ai_status.status === "LIVE";
      top.appendChild(badge(isLiveAi ? "b-positive" : "b-neutral", r.analysis_mode));
    }
    if (r.preview) {
      top.appendChild(badge("b-neutral", "LIVE AS-YOU-TYPE PREVIEW"));
    }
    card.appendChild(top);

    var conf = el("div", "row");
    conf.appendChild(el("span", null, "Confidence: " + r.confidence + "%"));
    var bar = el("div", "bar"), fill = el("span");
    fill.style.width = r.confidence + "%";
    bar.appendChild(fill); conf.appendChild(bar);
    conf.appendChild(el("span", null, "Speed: " + r.latency_ms + " ms | Urgency: " + r.urgency));
    card.appendChild(conf);

    if (r.sentence_check) {
      var sc = r.sentence_check;
      var scCls = sc.is_correct ? "box sentence-ok" :
        (sc.status.indexOf("GIBBERISH") !== -1 ? "box sentence-bad" : "box sentence-warn");
      var sBox = el("div", scCls);
      var sHead = el("div", "sentence-head");
      sHead.appendChild(el("strong", null, "Sentence Quality Check: " + sc.status + " (" + sc.score + "/100)"));
      sHead.appendChild(el("span", "chip", sc.source || "Grammar Engine"));
      sBox.appendChild(sHead);
      if (sc.issues && sc.issues.length) {
        var ul = el("ul", "issue-list");
        sc.issues.forEach(function (iss) { ul.appendChild(el("li", null, iss)); });
        sBox.appendChild(ul);
        var sug = el("div", null, "Suggested correction: " + sc.suggestion);
        sBox.appendChild(sug);
        if (r.preview && sc.suggestion && sc.status !== "GIBBERISH / INVALID") {
          var fixBtn = el("button", "mini apply-fix", "Apply Suggested Fix");
          fixBtn.type = "button";
          fixBtn.addEventListener("click", function () {
            $("review").value = sc.suggestion;
            schedulePreview(true);
          });
          sBox.appendChild(fixBtn);
        }
      } else {
        sBox.appendChild(el("div", null, sc.suggestion));
      }
      card.appendChild(sBox);
    }

    card.appendChild(box("Why this priority was chosen", r.priority_reason));
    card.appendChild(box("Submitted review (rendered safely as plain text)", r.original_review));
    if (r.security.threat_detected) {
      card.appendChild(box("Sanitized safe text (HTML-escaped)", r.sanitized_review));
    }

    var sec = r.security;
    var secText = sec.status + (sec.findings.length ? " — Rules triggered: " + sec.findings.map(function (f) {
      return f.type + ":" + f.rule;
    }).join(", ") : " — No threats detected");
    card.appendChild(box("Security Check (IBM Course 13)", secText));

    var kw = r.matched_keywords, kwBox = el("div", "box");
    kwBox.appendChild(el("small", null, "Key Words & Cues Detected (IBM Course 7)"));
    var any = kw.positive.length + kw.negative.length + kw.spam.length + kw.incident.length;
    if (!any) { kwBox.appendChild(document.createTextNode("General context evaluated (no specific flag keywords)")); }
    kwBox.appendChild(chips(kw.positive, "pos")); kwBox.appendChild(chips(kw.negative, "neg"));
    kwBox.appendChild(chips(kw.spam, "spam")); kwBox.appendChild(chips(kw.incident, "inc"));
    card.appendChild(kwBox);

    card.appendChild(box("How the AI / NLP classified this", r.explanation));
    if (r.ai_status) {
      var aiLine = r.ai_status.provider + " (" + r.ai_status.model + ") -> " + r.ai_status.status +
        (r.ai_status.http_status ? " [HTTP " + r.ai_status.http_status + "]" : "") +
        " in " + r.ai_status.latency_ms + " ms — " + r.ai_status.message;
      card.appendChild(box("AI Engine Status", aiLine));
    }

    var cbox = el("div", "box");
    cbox.appendChild(el("small", null, "IBM Course Concepts Activated by This Request"));
    if (r.preview && !(r.concepts_activated || []).length) {
      cbox.appendChild(document.createTextNode(
        "Live preview running (Courses 7, 8, 13). Click 'Analyze Review Now' to record metrics, JSON logs & Concept Timeline."
      ));
    }
    (r.concepts_activated || []).forEach(function (c) {
      var line = el("div", "concept-line");
      line.appendChild(el("b", null, "Course " + c.course_id + " (" + c.course_name + "): "));
      line.appendChild(document.createTextNode(c.reason + " [" + c.module + "]"));
      cbox.appendChild(line);
    });
    card.appendChild(cbox);
    return card;
  }

  function renderFeed(reviews) {
    var feed = $("feed");
    clear(feed);
    if (!reviews.length) { feed.appendChild(el("p", "note", "No reviews analyzed yet in this session.")); return; }
    reviews.slice(0, 8).forEach(function (r) { feed.appendChild(reviewCard(r)); });
  }
  function loadFeed() {
    return api("GET", "/api/reviews?limit=8").then(function (r) {
      if (r.status === 200) { renderFeed(r.json.data.reviews); }
    });
  }
  function animatePipeline(stages) {
    Object.keys(pipelineNodes).forEach(function (k) {
      pipelineNodes[k].className = "stage";
      pipelineNodes[k].lastChild.textContent = "queued";
    });
    stages.forEach(function (s, idx) {
      var node = pipelineNodes[s.stage];
      if (!node) { return; }
      setTimeout(function () {
        node.className = "stage running";
        node.lastChild.textContent = "running...";
        setTimeout(function () {
          node.className = "stage lit";
          node.lastChild.textContent = s.module + " · " + s.ms + " ms";
        }, 120);
      }, idx * 110);
    });
  }

  function updateAiPill(aiStatus) {
    if (!aiStatus) { return; }
    var p = $("pill-ai");
    p.title = aiStatus.message || "";
    if (aiStatus.status === "LIVE") {
      p.textContent = "AI: LIVE (" + aiStatus.model + " · " + aiStatus.latency_ms + " ms)";
      p.className = "pill up";
    } else if (aiStatus.status === "DISABLED") {
      p.textContent = "AI: Hybrid Local NLP";
      p.className = "pill info";
    } else {
      p.textContent = "AI: Hybrid NLP (" + (aiStatus.http_status ? "HTTP " + aiStatus.http_status : aiStatus.status) + ")";
      p.className = "pill warn";
    }
  }

  /* ---------- live as-you-type preview ---------- */
  function runLivePreview() {
    var toggle = $("live-type-toggle");
    if (!toggle || !toggle.checked) { return; }
    var product = ($("product").value || "").trim() || "Product";
    var category = $("category").value;
    var review = ($("review").value || "").trim();
    var res = $("result");
    if (review.length < 3) {
      clear(res);
      var msg = el("div", "empty-guide");
      msg.appendChild(el("h3", null, "Keep typing..."));
      msg.appendChild(el("p", null, "Type at least 3 characters to see live sentiment, security, and sentence correctness."));
      res.appendChild(msg);
      return;
    }
    if (previewController) { previewController.abort(); }
    previewController = typeof AbortController !== "undefined" ? new AbortController() : null;
    var opts = {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ product_name: product, category: category, review: review })
    };
    if (previewController) { opts.signal = previewController.signal; }
    fetch("/api/preview", opts).then(function (r) {
      return r.json().then(function (json) {
        if (r.status === 200 && json.data) {
          var data = json.data;
          clear(res);
          res.appendChild(reviewCard(data));
          updateShieldCard(data);
          updateAiPill(data.ai_status);
          (data.stages || []).forEach(function (s) {
            var node = pipelineNodes[s.stage];
            if (node) {
              node.className = "stage lit";
              node.lastChild.textContent = s.module + " · " + s.ms + " ms";
            }
          });
        }
      });
    }).catch(function () { /* ignore aborted stale typing requests */ });
  }

  function schedulePreview(immediate) {
    if (previewTimer) { clearTimeout(previewTimer); }
    previewTimer = setTimeout(runLivePreview, immediate ? 20 : 320);
  }

  $("review").addEventListener("input", function () { schedulePreview(false); });
  $("product").addEventListener("input", function () { schedulePreview(false); });
  $("category").addEventListener("change", function () { schedulePreview(true); });

  /* ---------- analyze ---------- */
  function analyze(product, category, review) {
    if (previewTimer) { clearTimeout(previewTimer); }
    if (previewController) { previewController.abort(); }
    var btn = $("analyze-btn"), err = $("form-error");
    err.textContent = ""; btn.disabled = true; btn.textContent = "Analyzing...";
    return api("POST", "/api/analyze", { product_name: product, category: category, review: review })
      .then(function (r) {
        if (r.status === 201) {
          var data = r.json.data;
          var res = $("result"); clear(res); res.appendChild(reviewCard(data));
          updateShieldCard(data);
          updateAiPill(data.ai_status);
          animatePipeline(data.stages);
          return Promise.all([loadFeed(), refresh()]);
        }
        var e = r.json.error || {};
        err.textContent = (e.message || "Request failed") + " " +
          ((e.details && e.details.errors) ? e.details.errors.join(" ") : "");
        return refresh();
      })
      .catch(function () { err.textContent = "Network error. Is the server running?"; })
      .then(function () { btn.disabled = false; btn.textContent = "Analyze Review Now"; });
  }
  $("review-form").addEventListener("submit", function (ev) {
    ev.preventDefault();
    analyze($("product").value, $("category").value, $("review").value);
  });
  document.querySelectorAll("[data-preset]").forEach(function (b) {
    b.addEventListener("click", function () {
      var p = PRESETS[b.getAttribute("data-preset")];
      $("product").value = p[0]; $("category").value = p[1]; $("review").value = p[2];
      analyze(p[0], p[1], p[2]);
    });
  });

  /* ---------- implementation modal ---------- */
  function closeModal() { $("impl-modal").classList.add("hidden"); }
  $("modal-close").addEventListener("click", closeModal);
  $("impl-modal").addEventListener("click", function (ev) {
    if (ev.target === $("impl-modal")) { closeModal(); }
  });
  document.addEventListener("keydown", function (ev) {
    if (ev.key === "Escape") { closeModal(); }
  });
  function openImplementationModal(courseId) {
    var title = $("modal-title"), sub = $("modal-sub"), body = $("modal-body");
    title.textContent = "Course " + courseId + " · Loading...";
    sub.textContent = ""; clear(body);
    $("impl-modal").classList.remove("hidden");
    api("GET", "/api/implementation/" + courseId, null, true).then(function (r) {
      if (r.status !== 200) {
        title.textContent = "Unable to load implementation details";
        return;
      }
      var c = r.json.data.course, p = r.json.data.preview;
      title.textContent = "Course " + c.course_id + ": " + c.course_name;
      sub.textContent = "IBM Curriculum: " + c.official_title + " | Status: " + c.display_status +
        " | Activations: " + c.activation_count;
      var dl = el("dl");
      dlRow(dl, "Concept", c.concept);
      dlRow(dl, "Module / File", c.module);
      dlRow(dl, "What it does", c.description);
      dlRow(dl, "How TrustLens uses it", c.how_trustlens_uses_it);
      dlRow(dl, "Live interaction", c.live_example);
      dlRow(dl, "Technical detail", c.technical_explanation);
      dlRow(dl, "Key symbols", (p.symbols || []).join(", "));
      if (c.limitation) { dlRow(dl, "Honest boundary", c.limitation); }
      if (c.last_reason) { dlRow(dl, "Last activation reason", c.last_reason); }
      body.appendChild(dl);
      body.appendChild(el("h3", null, "Real Source Excerpt: " + p.file + " (lines " + p.start_line + "-" + p.end_line + ")"));
      body.appendChild(el("pre", null, p.snippet));
      var jump = el("button", "primary", "Go to Live Feature: " + c.ui_component);
      jump.type = "button";
      jump.addEventListener("click", function () {
        closeModal();
        jumpToTarget(c.ui_target);
      });
      body.appendChild(jump);
      refresh();
    });
  }

  /* ---------- concept inspector ---------- */
  function dlRow(dl, k, v) { dl.appendChild(el("dt", null, k)); dl.appendChild(el("dd", null, v)); }
  function buildCourse(c) {
    var d = el("details", "course");
    d.setAttribute("data-course-id", c.course_id);
    var s = el("summary");
    var dot = el("span", "dot"); dot.setAttribute("data-role", "dot");
    s.appendChild(dot);
    s.appendChild(el("strong", null, "Course " + c.course_id));
    s.appendChild(el("span", null, c.course_name));
    var st = el("span", "st", c.display_status); st.setAttribute("data-role", "status");
    s.appendChild(st);
    var cnt = el("span", "count", "0 runs"); cnt.setAttribute("data-role", "count");
    s.appendChild(cnt);
    d.appendChild(s);
    var dl = el("dl");
    dlRow(dl, "Official IBM title", c.official_title);
    dlRow(dl, "Concept", c.concept);
    dlRow(dl, "What it does", c.description);
    dlRow(dl, "Module / File", c.module);
    dlRow(dl, "How TrustLens uses it", c.how_trustlens_uses_it);
    dlRow(dl, "When user interacts", c.live_example);
    dlRow(dl, "UI element", c.ui_component);
    dlRow(dl, "User action", c.user_action);
    dlRow(dl, "Technical detail", c.technical_explanation);
    if (c.limitation) { dlRow(dl, "Honest limitation", c.limitation); }
    var last = el("dd", null, "never"); last.setAttribute("data-role", "last");
    dl.appendChild(el("dt", null, "Last activated")); dl.appendChild(last);
    d.appendChild(dl);

    var actions = el("div", "course-actions");
    var explain = el("button", "goto", "View Implementation / Explain");
    explain.type = "button";
    explain.addEventListener("click", function () { openImplementationModal(c.course_id); });
    actions.appendChild(explain);

    var go = el("button", "mini", "Go to Feature: " + c.ui_component);
    go.type = "button";
    go.addEventListener("click", function () { jumpToTarget(c.ui_target); });
    actions.appendChild(go);
    d.appendChild(actions);
    return d;
  }
  function applyCourseVisibility(node, displayStatus, baseStatus) {
    var visible = activeFilter === "ALL" || displayStatus === activeFilter || baseStatus === activeFilter;
    node.classList.toggle("hidden", !visible);
  }
  function renderConcepts(data) {
    var box = $("courses");
    data.courses.forEach(function (c) {
      if (!courseNodes[c.course_id]) {
        courseNodes[c.course_id] = buildCourse(c);
        box.appendChild(courseNodes[c.course_id]);
      }
      var n = courseNodes[c.course_id];
      var st = n.querySelector("[data-role=status]");
      var dot = n.querySelector("[data-role=dot]");
      st.textContent = c.display_status;
      st.className = "st " + c.display_status.replace(/ /g, "-");
      n.classList.toggle("active", c.display_status === "ACTIVE");
      dot.className = c.display_status === "ACTIVE" ? "dot on" : "dot";
      applyCourseVisibility(n, c.display_status, c.status);
      n.querySelector("[data-role=count]").textContent = c.activation_count + " run(s)";
      n.querySelector("[data-role=last]").textContent = c.last_activated
        ? c.last_activated + (c.last_reason ? " — " + c.last_reason : "") : "never";
    });
    var lg = $("legend");
    if (!lg.firstChild) {
      Object.keys(data.legend).forEach(function (k) {
        var item = el("span");
        item.appendChild(el("span", "st " + k.replace(/ /g, "-"), k));
        item.appendChild(document.createTextNode(" " + data.legend[k]));
        lg.appendChild(item);
      });
    }
    var tl = $("timeline");
    clear(tl);
    if (!data.timeline.length) { tl.appendChild(el("li", "note", "No activations yet.")); }
    data.timeline.forEach(function (t) {
      var li = el("li");
      li.appendChild(el("b", null, "Course " + t.course_id + ": "));
      li.appendChild(document.createTextNode(t.reason));
      li.appendChild(el("small", null, t.timestamp.slice(11, 19) + " · req " + (t.request_id || "-")));
      tl.appendChild(li);
    });
  }
  document.querySelectorAll("[data-filter]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      activeFilter = btn.getAttribute("data-filter");
      document.querySelectorAll("[data-filter]").forEach(function (b) {
        b.classList.toggle("active", b === btn);
      });
      refresh();
    });
  });
  $("expand-all-btn").addEventListener("click", function () {
    Object.keys(courseNodes).forEach(function (k) { courseNodes[k].open = true; });
  });
  $("collapse-all-btn").addEventListener("click", function () {
    Object.keys(courseNodes).forEach(function (k) { courseNodes[k].open = false; });
  });

  /* ---------- API inspector buttons ---------- */
  document.querySelectorAll("[data-inspect]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      api("GET", btn.getAttribute("data-inspect"), null, true);
    });
  });

  /* ---------- logs ---------- */
  function renderLogs(logs) {
    var body = $("log-body");
    clear(body);
    logs.slice(0, 15).forEach(function (l) {
      var tr = el("tr");
      tr.appendChild(el("td", null, l.timestamp.slice(11, 23)));
      tr.appendChild(el("td", "lvl-" + l.level, l.level));
      tr.appendChild(el("td", null, l.endpoint));
      tr.appendChild(el("td", null, l.latency_ms === null ? "-" : l.latency_ms + " ms"));
      tr.appendChild(el("td", null, l.message));
      tr.appendChild(el("td", null, (l.concepts_used || []).map(function (c) { return "C" + c; }).join(" ")));
      body.appendChild(tr);
    });
    $("log-raw").textContent = logs.length ? JSON.stringify(logs[0], null, 2) : "-";
  }

  /* ---------- real-time git & github mirror ---------- */
  function safeGithubLink(url, label) {
    if (!url || url.indexOf("https://github.com/") !== 0) {
      return document.createTextNode(label || url || "");
    }
    var a = el("a", "ext-link", label || url);
    a.href = url;
    a.target = "_blank";
    a.rel = "noopener noreferrer";
    return a;
  }

  function updateCiPill(ci) {
    if (!ci) { return; }
    var p = $("pill-ci");
    p.textContent = "CI/CD: " + ci.status;
    p.title = ci.remote_status || "";
    p.className = "pill " + (
      ci.status === "PASSING" ? "up" :
        ci.status === "FAILING" ? "down" :
          (ci.status === "RUNNING" || ci.status === "CONFIGURED") ? "warn" : "down"
    );
  }

  function renderGit(git) {
    var bp = $("pill-branch"), cp = $("pill-commit");
    bp.textContent = "Branch: " + git.branch + (git.sync_status === "SYNCED" ? " (Synced)" : "");
    cp.textContent = "Commit: " + git.commit;
    bp.className = "pill " + (git.repository && git.branch !== "UNAVAILABLE" ? "up" : "warn");
    cp.className = "pill " + (git.repository && git.commit !== "UNAVAILABLE" ? "up" : "warn");
    $("foot-git").textContent = "Git: " + git.branch + " @ " + git.commit +
      (git.sync_status ? " (" + git.sync_status + ")" : "");
    if (git.ci) { updateCiPill(git.ci); }

    var gk = $("git-kpis");
    if (gk) {
      clear(gk);
      gk.appendChild(kpi("Current Branch", git.branch, git.repository ? "green" : "red"));
      gk.appendChild(kpi("Latest Commit", git.commit));
      gk.appendChild(kpi("GitHub Sync", git.sync_status || "LOCAL ONLY",
        git.sync_status === "SYNCED" ? "green" : "amber"));
      var treeText = !git.repository ? "UNAVAILABLE" :
        (git.working_tree_clean ? "CLEAN" : git.changes.length + " CHANGE(S)");
      gk.appendChild(kpi("Working Tree", treeText, git.working_tree_clean ? "green" : "amber"));
    }

    var tbody = $("git-commits");
    if (tbody) {
      clear(tbody);
      if (!git.commits || !git.commits.length) {
        var emptyTr = el("tr");
        var td = el("td", null, "No commits yet in this repository.");
        td.colSpan = 4;
        emptyTr.appendChild(td);
        tbody.appendChild(emptyTr);
      } else {
        git.commits.forEach(function (c) {
          var tr = el("tr");
          var htd = el("td");
          htd.appendChild(el("span", "chip inc", c.hash));
          tr.appendChild(htd);
          tr.appendChild(el("td", null, c.author));
          tr.appendChild(el("td", null, c.when));
          tr.appendChild(el("td", null, c.message));
          tbody.appendChild(tr);
        });
      }
    }

    var gh = git.github || {};
    var rem = $("git-remote");
    if (rem) {
      clear(rem);
      rem.appendChild(el("small", null, "GitHub Repository Status (Live Remote Mirror)"));
      if (gh.configured && gh.web_url) {
        rem.appendChild(safeGithubLink(gh.web_url, gh.web_url));
        var stateLine = " — Tracking: " + (git.upstream || "none") + " (" + (git.sync_status || "LOCAL") + ")";
        if (gh.reachable && gh.pushed_at) {
          stateLine += " | Last pushed to GitHub: " + gh.pushed_at;
        } else if (gh.error) {
          stateLine += " | Remote check: " + gh.error;
        }
        rem.appendChild(document.createTextNode(stateLine));
      } else {
        rem.appendChild(document.createTextNode("No GitHub origin remote configured."));
      }
    }

    var ciBox = $("git-ci-box");
    if (ciBox) {
      clear(ciBox);
      ciBox.appendChild(el("small", null, "GitHub Actions CI/CD Status (Course 12)"));
      var ciInfo = git.ci || {};
      var run = ciInfo.latest_run || gh.latest_run;
      if (run) {
        var outcome = (run.conclusion || run.status || "active").toUpperCase();
        ciBox.appendChild(el("span", "badge " + (outcome === "SUCCESS" ? "b-positive" :
          outcome === "FAILURE" ? "b-negative" : "b-spam"), outcome));
        ciBox.appendChild(document.createTextNode(
          " " + run.name + " #" + run.run_number + " (" + run.branch + " @ " + run.sha + ") — "
        ));
        if (run.html_url) { ciBox.appendChild(safeGithubLink(run.html_url, "Open Workflow Run")); }
      } else if (gh.reachable && gh.workflow_state === "active") {
        ciBox.appendChild(el("span", "badge b-neutral", "ACTIVE WORKFLOW"));
        ciBox.appendChild(document.createTextNode(" TrustLens CI registered on GitHub — "));
        ciBox.appendChild(safeGithubLink(gh.actions_url, "Open GitHub Actions"));
      } else {
        ciBox.appendChild(document.createTextNode(ciInfo.remote_status || "Configured locally (.github/workflows/ci.yml)."));
      }
    }

    var br = $("git-branches");
    if (br) {
      clear(br);
      br.appendChild(el("small", null, "Local & GitHub Remote Branches"));
      var localTxt = "Local: " + (git.branches && git.branches.length ? git.branches.join(", ") : "None");
      var ghBranches = (gh.remote_branches || []).map(function (b) { return b.name + " @ " + b.sha; });
      var remoteTxt = ghBranches.length
        ? " | On GitHub: " + ghBranches.join(", ")
        : (git.remote_branches && git.remote_branches.length ? " | Tracking: " + git.remote_branches.join(", ") : "");
      br.appendChild(document.createTextNode(localTxt + remoteTxt));
    }

    var prot = $("git-protection");
    if (prot) {
      clear(prot);
      prot.appendChild(el("small", null, ".gitignore Secret Protection (Courses 5 & 13)"));
      prot.appendChild(document.createTextNode(
        git.env_ignored
          ? ".env is PROTECTED & ignored by Git — your SambaNova API key is never committed or pushed."
          : "Warning: .env ignore rule could not be verified."
      ));
    }

    var ch = $("git-changes");
    if (ch) {
      clear(ch);
      if (!git.repository) {
        ch.appendChild(el("li", null, "Git repository not initialized."));
      } else if (!git.changes || !git.changes.length) {
        var okLi = el("li");
        okLi.appendChild(el("span", "pass", "CLEAN"));
        okLi.appendChild(document.createTextNode(" Working tree matches committed snapshot."));
        ch.appendChild(okLi);
      } else {
        git.changes.forEach(function (f) {
          var li = el("li");
          li.appendChild(el("span", "skip", f.status));
          li.appendChild(document.createTextNode(" " + f.path));
          ch.appendChild(li);
        });
      }
    }
  }

  var gitBtn = $("git-refresh-btn");
  if (gitBtn) {
    gitBtn.addEventListener("click", function () {
      gitBtn.disabled = true;
      gitBtn.textContent = "Syncing with GitHub...";
      api("GET", "/api/git?active=1&refresh=1", null, true)
        .then(function (r) {
          if (r.status === 200) { renderGit(r.json.data); }
          return refresh();
        })
        .then(function () {
          gitBtn.disabled = false;
          gitBtn.textContent = "Refresh Git Status Now";
        });
    });
  }

  /* ---------- polling ---------- */
  function refresh() {
    return Promise.all([
      api("GET", "/api/metrics").then(function (r) { if (r.status === 200) { renderMetrics(r.json.data); } }),
      api("GET", "/api/logs?limit=15").then(function (r) { if (r.status === 200) { renderLogs(r.json.data.logs); } }),
      api("GET", "/api/concepts").then(function (r) { if (r.status === 200) { renderConcepts(r.json.data); } }),
      api("GET", "/api/git").then(function (r) { if (r.status === 200) { renderGit(r.json.data); } })
    ]).catch(function () {
      var pill = $("pill-status"); pill.textContent = "System: DOWN"; pill.className = "pill down";
    });
  }

  /* ---------- engineering panel ---------- */
  function card(title) { var c = el("div", "card"); c.appendChild(el("h3", null, title)); return c; }
  function line(c, text, cls) { c.appendChild(el("p", cls, text)); }
  function renderProject(d) {
    renderGit(d.git);
    var aiPill = $("pill-ai");
    aiPill.textContent = "AI: " + d.environment.ai_provider + " (" + d.environment.ai_model + ")";
    aiPill.className = "pill " + (d.environment.ai_key_configured ? "info" : "warn");
    updateCiPill(d.ci);
    $("pill-stateless").className = "pill info";

    var pipe = $("pipeline");
    clear(pipe);
    d.pipeline.forEach(function (name) {
      var s = el("div", "stage"); s.appendChild(el("span", null, name)); s.appendChild(el("small", null, "waiting"));
      pipelineNodes[name] = s; pipe.appendChild(s);
    });
    var calms = $("calms");
    clear(calms);
    d.calms.forEach(function (c) {
      var x = el("div", "calm"); x.appendChild(el("b", null, c.letter + " — " + c.name));
      x.appendChild(el("div", null, c.text)); calms.appendChild(x);
    });

    var g = $("eng-grid"); clear(g);
    var env = card("12-Factor / Cloud & AI Config (Course 2)");
    var envPills = el("div", "inline-pills");
    envPills.appendChild(el("span", "pill info", "12-Factor Stateless Mode"));
    var engHealth = el("span", "pill " + (healthState === "UP" ? "up" : "warn"),
      "Health: " + healthState.toUpperCase());
    engHealth.id = "eng-health-pill";
    envPills.appendChild(engHealth);
    env.appendChild(envPills);
    line(env, "Environment: " + d.environment.environment);
    line(env, "Secret loaded from: " + d.environment.secret_source + " (value never shown)");
    line(env, "AI Provider: " + d.environment.ai_provider + " | Model: " + d.environment.ai_model);
    line(env, "AI API Key: " + (d.environment.ai_key_configured ? "configured in .env (value hidden)" : "not set"));
    line(env, "Storage: " + d.environment.storage + " | Stateless: yes");
    line(env, "Cloud deployed: no (runs locally)"); g.appendChild(env);

    var git = card("Git and GitHub (Course 5)");
    line(git, "Repository: " + (d.git.repository ? "found" : "not initialised (run git init)"));
    line(git, "Branch: " + d.git.branch + " | Commit: " + d.git.commit); g.appendChild(git);

    var sh = card("Shell Automation (Course 6)");
    d.scripts.forEach(function (s) { line(sh, s.name + ": " + (s.present ? "present" : "missing")); });
    g.appendChild(sh);

    var cicd = card("CI/CD Automation (Course 12)");
    var ciBadgeRow = el("div", "inline-pills");
    ciBadgeRow.appendChild(el("span", "st " + d.ci.status, d.ci.status));
    cicd.appendChild(ciBadgeRow);
    line(cicd, "Triggers: " + d.ci.triggers.join(", "));
    line(cicd, "Steps: " + d.ci.steps.join(", "));
    line(cicd, "Remote result: " + d.ci.remote_status); g.appendChild(cicd);

    var sp = card("Agile / Scrum Sprint Board (Course 3 · Demo)");
    d.sprint_board.forEach(function (s) {
      var done = s.items.filter(function (i) { return i.done; }).length;
      var shd = el("div", "sprint-head");
      shd.appendChild(el("strong", null, s.name));
      shd.appendChild(el("span", "st " + (s.status === "DONE" ? "IMPLEMENTED" : "DEMONSTRATED"),
        s.status + " " + done + "/" + s.items.length));
      sp.appendChild(shd);
      var ul = el("ul");
      s.items.forEach(function (i) { ul.appendChild(el("li", null, (i.done ? "Done: " : "Pending: ") + i.title)); });
      sp.appendChild(ul);
    });
    g.appendChild(sp);

    var arch = card("SDLC & Modular Monolith (Courses 4, 10)");
    d.sdlc.forEach(function (s) { line(arch, s.phase + ": " + s.evidence); });
    d.architecture.forEach(function (m) { line(arch, m.module + " — " + m.role); });
    line(arch, "Modular monolith with microservice-style boundaries. No independent services or serverless functions.");
    g.appendChild(arch);

    var ct = card("Containers & Orchestration (Course 9)");
    var ctPills = el("div", "inline-pills");
    ctPills.appendChild(el("span", "st NOT-DEPLOYED", "Docker: " + d.containers.docker));
    ctPills.appendChild(el("span", "st NOT-DEPLOYED", "Kubernetes: " + d.containers.kubernetes));
    ctPills.appendChild(el("span", "st NOT-DEPLOYED", "OpenShift: " + d.containers.openshift));
    ct.appendChild(ctPills);
    line(ct, d.containers.note); g.appendChild(ct);
  }

  /* ---------- self-test ---------- */
  $("test-btn").addEventListener("click", function () {
    var btn = $("test-btn"), sum = $("test-summary"), bddSum = $("bdd-summary"), list = $("test-list");
    btn.disabled = true; btn.textContent = "Running real pytest + behave...";
    sum.textContent = "Executing pytest & behave on server..."; bddSum.textContent = ""; clear(list);
    api("POST", "/api/run-self-check").then(function (r) {
      if (r.status !== 200) {
        sum.textContent = (r.json.error && r.json.error.message) || "Self-check failed to run.";
        return;
      }
      var d = r.json.data;
      sum.textContent = "pytest: " + d.passed + " passed, " + d.failed + " failed, " + d.skipped + " skipped of " +
        d.total + " tests in " + d.duration_ms + " ms" + (d.error ? " — " + d.error : "");
      if (d.bdd) {
        bddSum.textContent = "behave BDD (" + d.bdd.total + " scenarios): " +
          d.bdd.passed + " passed, " + d.bdd.failed + " failed, " + d.bdd.skipped + " skipped" +
          (d.bdd.scenarios && d.bdd.scenarios.length ? " — " + d.bdd.scenarios.join(" | ") : "");
      }
      d.results.forEach(function (t) {
        var li = el("li");
        var cls = t.outcome === "PASSED" ? "pass" : t.outcome === "SKIPPED" ? "skip" : "failx";
        li.appendChild(el("span", cls, t.outcome));
        li.appendChild(el("span", "chip", t.group));
        li.appendChild(el("span", null, t.name));
        list.appendChild(li);
      });
      return refresh();
    }).catch(function () { sum.textContent = "Network error."; })
      .then(function () { btn.disabled = false; btn.textContent = "Run Live TDD & Security Self-Test"; });
  });

  /* ---------- start ---------- */
  api("GET", "/api/project-info").then(function (r) {
    if (r.status === 200) { renderProject(r.json.data); }
    return refresh();
  }).then(loadFeed);
  setInterval(refresh, pollMs);
})();
