/* Family Gift Exchange — Client Controller */
(() => {
  const MAX_PARTICIPANTS = 20;
  const STORAGE_KEY = "family_gift_exchange_v1";

  const state = {
    people: [], // [{ name, spouse, children: [], last_year_recipient }]
    expandedName: null,
    currentDraw: null, // { giver: recipient }
    assignments: [], // [{ giver, recipient }]
    runCount: 0,
    pendingImportedDraw: null,
  };

  // DOM references
  const els = {
    addForm: document.getElementById("add-member-form"),
    nameInput: document.getElementById("input-member-name"),
    addBtn: document.getElementById("btn-add-member"),
    formError: document.getElementById("form-error"),
    memberCounter: document.getElementById("member-counter"),
    memberList: document.getElementById("member-list"),
    emptyRoster: document.getElementById("empty-roster"),

    btnLoadSample: document.getElementById("btn-load-sample"),
    inputImportJson: document.getElementById("input-import-json"),
    btnClearAll: document.getElementById("btn-clear-all"),

    importBanner: document.getElementById("import-history-banner"),
    btnApplyImported: document.getElementById("btn-apply-imported-history"),
    btnDismissBanner: document.getElementById("btn-dismiss-banner"),

    btnRunDraw: document.getElementById("btn-run-draw"),
    btnRerunDraw: document.getElementById("btn-rerun-draw"),
    drawBadge: document.getElementById("draw-badge"),
    drawError: document.getElementById("draw-error"),
    resultsArea: document.getElementById("results-area"),
    resultsList: document.getElementById("results-list"),
    emptyResults: document.getElementById("empty-results"),
    btnCopyResults: document.getElementById("btn-copy-results"),
    btnExportJson: document.getElementById("btn-export-json"),
    btnClearHistory: document.getElementById("btn-clear-history"),

    toast: document.getElementById("toast"),
  };

  let toastTimer = null;

  function showToast(message) {
    els.toast.textContent = message;
    els.toast.classList.remove("hidden");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => {
      els.toast.classList.add("hidden");
    }, 3200);
  }

  function normalizeName(name) {
    return name.trim().replace(/\s+/g, " ");
  }

  function findPerson(name) {
    return state.people.find((p) => p.name === name);
  }

  function getParentsOf(name) {
    return state.people
      .filter((p) => Array.isArray(p.children) && p.children.includes(name))
      .map((p) => p.name);
  }

  function saveToStorage() {
    try {
      localStorage.setItem(
        STORAGE_KEY,
        JSON.stringify({
          people: state.people,
          currentDraw: state.currentDraw,
          assignments: state.assignments,
          runCount: state.runCount,
        })
      );
    } catch {
      // Ignore storage quota / privacy mode errors.
    }
  }

  function loadFromStorage() {
    try {
      const raw = localStorage.getItem(STORAGE_KEY);
      if (!raw) return;
      const parsed = JSON.parse(raw);
      if (Array.isArray(parsed.people)) {
        state.people = parsed.people.map(sanitizePerson);
      }
      if (parsed.currentDraw && Array.isArray(parsed.assignments)) {
        state.currentDraw = parsed.currentDraw;
        state.assignments = parsed.assignments;
        state.runCount = Number(parsed.runCount) || 1;
      }
    } catch {
      // Ignore corrupt saved state.
    }
  }

  function sanitizePerson(p) {
    return {
      name: normalizeName(String(p.name || "")),
      spouse: p.spouse ? normalizeName(String(p.spouse)) : null,
      children: Array.isArray(p.children)
        ? p.children.map((c) => normalizeName(String(c))).filter(Boolean)
        : [],
      last_year_recipient: p.last_year_recipient
        ? normalizeName(String(p.last_year_recipient))
        : null,
    };
  }

  function setFormError(msg) {
    if (!msg) {
      els.formError.textContent = "";
      els.formError.classList.add("hidden");
    } else {
      els.formError.textContent = msg;
      els.formError.classList.remove("hidden");
    }
  }

  function setDrawError(msg) {
    if (!msg) {
      els.drawError.textContent = "";
      els.drawError.classList.add("hidden");
    } else {
      els.drawError.textContent = msg;
      els.drawError.classList.remove("hidden");
    }
  }

  function invalidateDraw() {
    state.currentDraw = null;
    state.assignments = [];
    state.runCount = 0;
    setDrawError("");
  }

  // --- Mutations ---

  function addMember(rawName) {
    setFormError("");
    const name = normalizeName(rawName);
    if (!name) {
      setFormError("Please enter a name.");
      return;
    }
    if (state.people.length >= MAX_PARTICIPANTS) {
      setFormError(`Maximum of ${MAX_PARTICIPANTS} family members reached.`);
      return;
    }
    if (state.people.some((p) => p.name.toLowerCase() === name.toLowerCase())) {
      setFormError(`"${name}" is already in the family list.`);
      return;
    }

    state.people.push({
      name,
      spouse: null,
      children: [],
      last_year_recipient: null,
    });
    state.expandedName = name;
    invalidateDraw();
    saveToStorage();
    render();
    els.nameInput.value = "";
    els.nameInput.focus();
  }

  function removeMember(name) {
    state.people = state.people.filter((p) => p.name !== name);
    for (const p of state.people) {
      if (p.spouse === name) p.spouse = null;
      if (p.last_year_recipient === name) p.last_year_recipient = null;
      p.children = p.children.filter((c) => c !== name);
    }
    if (state.expandedName === name) {
      state.expandedName = null;
    }
    invalidateDraw();
    saveToStorage();
    render();
  }

  function setSpouse(personName, newSpouseName) {
    const person = findPerson(personName);
    if (!person) return;

    const targetName = newSpouseName || null;

    // Clear previous spouse link on both sides.
    if (person.spouse) {
      const oldSpouse = findPerson(person.spouse);
      if (oldSpouse && oldSpouse.spouse === personName) {
        oldSpouse.spouse = null;
      }
      person.spouse = null;
    }

    if (targetName && targetName !== personName) {
      const target = findPerson(targetName);
      if (!target) return;

      // If target had another spouse, unlink them first.
      if (target.spouse && target.spouse !== personName) {
        const prevPartner = findPerson(target.spouse);
        if (prevPartner && prevPartner.spouse === targetName) {
          prevPartner.spouse = null;
        }
      }

      person.spouse = targetName;
      target.spouse = personName;

      // Ensure spouses aren't accidentally listed as each other's child.
      person.children = person.children.filter((c) => c !== targetName);
      target.children = target.children.filter((c) => c !== personName);
    }

    invalidateDraw();
    saveToStorage();
    render();
  }

  function toggleChild(parentName, childName) {
    const parent = findPerson(parentName);
    if (!parent || parentName === childName) return;

    const idx = parent.children.indexOf(childName);
    if (idx >= 0) {
      parent.children.splice(idx, 1);
    } else {
      parent.children.push(childName);
      // Avoid contradictory inverse parent-child edge.
      const child = findPerson(childName);
      if (child) {
        child.children = child.children.filter((c) => c !== parentName);
      }
    }

    invalidateDraw();
    saveToStorage();
    render();
  }

  function setLastYear(giverName, recipientName) {
    const giver = findPerson(giverName);
    if (!giver) return;
    giver.last_year_recipient = recipientName || null;
    invalidateDraw();
    saveToStorage();
    render();
  }

  // --- API Calls ---

  async function runDraw({ isRerun = false } = {}) {
    setDrawError("");
    if (state.people.length < 2) {
      setDrawError("Add at least 2 family members before running the exchange.");
      return;
    }

    els.btnRunDraw.disabled = true;
    els.btnRerunDraw.disabled = true;

    try {
      const response = await fetch("/api/draw", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          people: state.people,
          previous_draw: isRerun ? state.currentDraw : null,
        }),
      });
      const data = await response.json();

      if (!response.ok) {
        setDrawError(data.error || "Could not generate a valid gift exchange.");
        return;
      }

      state.currentDraw = data.draw;
      state.assignments = data.assignments;
      state.runCount = isRerun ? state.runCount + 1 : 1;
      saveToStorage();
      render();
      showToast(isRerun ? `Fresh draw generated (Draw #${state.runCount}).` : "Gift exchange ready!");
    } catch {
      setDrawError("Unable to reach the Python server. Make sure app.py is running.");
    } finally {
      els.btnRunDraw.disabled = false;
      els.btnRerunDraw.disabled = false;
    }
  }

  async function flagAsLastYearAndRerun(giver, recipient) {
    const person = findPerson(giver);
    if (!person) return;
    person.last_year_recipient = recipient;
    saveToStorage();
    render();
    showToast(`Recorded ${giver} → ${recipient} as last year's match. Rerunning...`);
    await runDraw({ isRerun: true });
  }

  async function loadSampleFamily() {
    try {
      const response = await fetch("/api/sample");
      const data = await response.json();
      if (!response.ok || !Array.isArray(data.people)) {
        showToast("Could not load sample family.");
        return;
      }
      state.people = data.people.map(sanitizePerson);
      state.expandedName = state.people[0]?.name || null;
      state.pendingImportedDraw = null;
      invalidateDraw();
      saveToStorage();
      render();
      showToast("Loaded 8-person sample family.");
    } catch {
      showToast("Unable to reach the Python server.");
    }
  }

  function exportJson() {
    const payload = {
      exported_at: new Date().toISOString(),
      people: state.people,
      last_draw: state.currentDraw,
    };
    const blob = new Blob([JSON.stringify(payload, null, 2)], {
      type: "application/json",
    });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    const year = new Date().getFullYear();
    link.href = url;
    link.download = `family-gift-exchange-${year}.json`;
    document.body.appendChild(link);
    link.click();
    link.remove();
    URL.revokeObjectURL(url);
    showToast("Saved JSON file for next year!");
  }

  function handleImportFile(event) {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file) return;

    const reader = new FileReader();
    reader.onload = () => {
      try {
        const data = JSON.parse(String(reader.result || "{}"));
        const rawPeople = Array.isArray(data) ? data : data.people;
        if (!Array.isArray(rawPeople) || rawPeople.length === 0) {
          showToast("That JSON file does not contain a valid family list.");
          return;
        }
        if (rawPeople.length > MAX_PARTICIPANTS) {
          showToast(`Imported file has more than ${MAX_PARTICIPANTS} people.`);
          return;
        }
        state.people = rawPeople.map(sanitizePerson).filter((p) => p.name);
        state.expandedName = null;
        invalidateDraw();

        if (data.last_draw && typeof data.last_draw === "object") {
          state.pendingImportedDraw = data.last_draw;
        } else {
          state.pendingImportedDraw = null;
        }

        saveToStorage();
        render();
        showToast(`Imported ${state.people.length} family members.`);
      } catch {
        showToast("Could not read JSON file. Please check the format.");
      }
    };
    reader.readAsText(file);
  }

  function applyImportedHistory() {
    if (!state.pendingImportedDraw) return;
    let applied = 0;
    for (const person of state.people) {
      const prev = state.pendingImportedDraw[person.name];
      if (prev && findPerson(prev) && prev !== person.name) {
        person.last_year_recipient = prev;
        applied += 1;
      }
    }
    state.pendingImportedDraw = null;
    invalidateDraw();
    saveToStorage();
    render();
    showToast(`Applied ${applied} last-year matches from the imported file.`);
  }

  async function copyResultsToClipboard() {
    if (!state.assignments.length) return;
    const text = state.assignments
      .map((a, idx) => `${idx + 1}. ${a.giver} → ${a.recipient}`)
      .join("\n");
    try {
      await navigator.clipboard.writeText(text);
      showToast("Copied gift exchange list to clipboard!");
    } catch {
      showToast("Could not copy automatically — please select and copy the list.");
    }
  }

  // --- Rendering ---

  function makeTag(text, variant = "") {
    const span = document.createElement("span");
    span.className = variant ? `tag ${variant}` : "tag";
    span.textContent = text;
    return span;
  }

  function renderMemberCard(person) {
    const isExpanded = state.expandedName === person.name;
    const parents = getParentsOf(person.name);
    const others = state.people.filter((p) => p.name !== person.name);

    const card = document.createElement("article");
    card.className = isExpanded ? "member-card expanded" : "member-card";

    // Summary row
    const summary = document.createElement("div");
    summary.className = "member-summary";
    summary.addEventListener("click", () => {
      state.expandedName = isExpanded ? null : person.name;
      render();
    });

    const info = document.createElement("div");
    info.className = "member-info";

    const nameRow = document.createElement("div");
    nameRow.className = "member-name-row";

    const avatar = document.createElement("span");
    avatar.className = "member-avatar";
    avatar.textContent = person.name.charAt(0).toUpperCase();

    const nameEl = document.createElement("span");
    nameEl.className = "member-name";
    nameEl.textContent = person.name;

    nameRow.append(avatar, nameEl);
    info.appendChild(nameRow);

    const badges = document.createElement("div");
    badges.className = "badge-row";
    if (person.spouse) {
      badges.appendChild(makeTag(`Spouse: ${person.spouse}`, "spouse"));
    }
    if (person.children.length) {
      badges.appendChild(makeTag(`Children: ${person.children.join(", ")}`, "family"));
    }
    if (parents.length) {
      badges.appendChild(makeTag(`Parents: ${parents.join(", ")}`, "family"));
    }
    if (person.last_year_recipient) {
      badges.appendChild(makeTag(`Last year: ${person.last_year_recipient}`, "history"));
    }
    if (!badges.childElementCount) {
      badges.appendChild(makeTag("No exclusions set yet"));
    }
    info.appendChild(badges);

    const actions = document.createElement("div");
    actions.className = "member-actions";

    const editBtn = document.createElement("button");
    editBtn.type = "button";
    editBtn.className = "icon-btn";
    editBtn.textContent = isExpanded ? "Done" : "Edit";
    editBtn.addEventListener("click", (e) => {
      e.stopPropagation();
      state.expandedName = isExpanded ? null : person.name;
      render();
    });

    const removeBtn = document.createElement("button");
    removeBtn.type = "button";
    removeBtn.className = "icon-btn remove";
    removeBtn.textContent = "Remove";
    removeBtn.addEventListener("click", (e) => {
      e.stopPropagation();
      removeMember(person.name);
    });

    actions.append(editBtn, removeBtn);
    summary.append(info, actions);
    card.appendChild(summary);

    // Editor drawer
    if (isExpanded) {
      const editor = document.createElement("div");
      editor.className = "member-editor";

      if (others.length === 0) {
        const note = document.createElement("p");
        note.className = "field-note";
        note.textContent = "Add more family members to link spouses, children, or last year's match.";
        editor.appendChild(note);
      } else {
        const grid = document.createElement("div");
        grid.className = "field-grid";

        // Spouse select
        const spouseField = document.createElement("div");
        spouseField.className = "field";
        const spouseLabel = document.createElement("label");
        spouseLabel.textContent = "Spouse (both ways)";
        const spouseSelect = document.createElement("select");

        const noneSpouseOpt = document.createElement("option");
        noneSpouseOpt.value = "";
        noneSpouseOpt.textContent = "None";
        spouseSelect.appendChild(noneSpouseOpt);

        for (const other of others) {
          // Don't offer own parent or child as spouse.
          if (parents.includes(other.name) || person.children.includes(other.name)) {
            continue;
          }
          const opt = document.createElement("option");
          opt.value = other.name;
          opt.textContent = other.name;
          if (person.spouse === other.name) opt.selected = true;
          spouseSelect.appendChild(opt);
        }
        spouseSelect.addEventListener("change", (e) => {
          setSpouse(person.name, e.target.value);
        });
        spouseField.append(spouseLabel, spouseSelect);

        // Last year select
        const lastYearField = document.createElement("div");
        lastYearField.className = "field";
        const lastYearLabel = document.createElement("label");
        lastYearLabel.textContent = "Gave to Last Year (optional)";
        const lastYearSelect = document.createElement("select");

        const noneLastOpt = document.createElement("option");
        noneLastOpt.value = "";
        noneLastOpt.textContent = "Unknown / None";
        lastYearSelect.appendChild(noneLastOpt);

        for (const other of others) {
          const opt = document.createElement("option");
          opt.value = other.name;
          opt.textContent = other.name;
          if (person.last_year_recipient === other.name) opt.selected = true;
          lastYearSelect.appendChild(opt);
        }
        lastYearSelect.addEventListener("change", (e) => {
          setLastYear(person.name, e.target.value);
        });
        lastYearField.append(lastYearLabel, lastYearSelect);

        grid.append(spouseField, lastYearField);
        editor.appendChild(grid);

        // Children selector
        const childField = document.createElement("div");
        childField.className = "field";
        const childLabel = document.createElement("span");
        childLabel.className = "field-label";
        childLabel.textContent = "Children (excludes parent ↔ child both ways)";

        const childGrid = document.createElement("div");
        childGrid.className = "children-grid";

        const eligibleChildren = others.filter(
          (o) => o.name !== person.spouse && !parents.includes(o.name)
        );

        if (eligibleChildren.length === 0) {
          const noneNote = document.createElement("span");
          noneNote.className = "field-note";
          noneNote.textContent = "No other eligible family members.";
          childGrid.appendChild(noneNote);
        } else {
          for (const other of eligibleChildren) {
            const selected = person.children.includes(other.name);
            const chip = document.createElement("label");
            chip.className = selected ? "child-chip selected" : "child-chip";

            const checkbox = document.createElement("input");
            checkbox.type = "checkbox";
            checkbox.checked = selected;
            checkbox.addEventListener("change", () => {
              toggleChild(person.name, other.name);
            });

            const text = document.createElement("span");
            text.textContent = selected ? `✓ ${other.name}` : other.name;

            chip.append(checkbox, text);
            childGrid.appendChild(chip);
          }
        }

        childField.append(childLabel, childGrid);
        editor.appendChild(childField);
      }

      card.appendChild(editor);
    }

    return card;
  }

  function render() {
    // Counter & add button
    const count = state.people.length;
    els.memberCounter.textContent = `${count} / ${MAX_PARTICIPANTS}`;
    els.addBtn.disabled = count >= MAX_PARTICIPANTS;
    els.nameInput.disabled = count >= MAX_PARTICIPANTS;

    // Import banner
    if (state.pendingImportedDraw) {
      els.importBanner.classList.remove("hidden");
    } else {
      els.importBanner.classList.add("hidden");
    }

    // Roster list
    els.memberList.innerHTML = "";
    if (count === 0) {
      els.emptyRoster.classList.remove("hidden");
    } else {
      els.emptyRoster.classList.add("hidden");
      for (const person of state.people) {
        els.memberList.appendChild(renderMemberCard(person));
      }
    }

    // Draw controls & results
    els.btnRunDraw.disabled = count < 2;
    const hasResults = state.assignments.length > 0;

    if (hasResults) {
      els.btnRunDraw.classList.add("hidden");
      els.btnRerunDraw.classList.remove("hidden");
      els.drawBadge.textContent = `Draw #${state.runCount}`;
      els.drawBadge.classList.remove("hidden");
      els.resultsArea.classList.remove("hidden");
      els.emptyResults.classList.add("hidden");

      els.resultsList.innerHTML = "";
      state.assignments.forEach(({ giver, recipient }, idx) => {
        const li = document.createElement("li");
        li.className = "result-row";
        li.style.animationDelay = `${Math.min(idx * 20, 220)}ms`;

        const pair = document.createElement("div");
        pair.className = "pair-display";

        const giverSpan = document.createElement("span");
        giverSpan.className = "giver-name";
        giverSpan.textContent = giver;

        const arrow = document.createElement("span");
        arrow.className = "arrow";
        arrow.setAttribute("aria-hidden", "true");
        arrow.textContent = "→";

        const recipientSpan = document.createElement("span");
        recipientSpan.className = "recipient-name";
        recipientSpan.textContent = recipient;

        pair.append(giverSpan, arrow, recipientSpan);

        const flagBtn = document.createElement("button");
        flagBtn.type = "button";
        flagBtn.className = "flag-btn";
        flagBtn.title = `Record that ${giver} gave to ${recipient} last year and rerun`;
        flagBtn.textContent = "Had them last year";
        flagBtn.addEventListener("click", () => {
          flagAsLastYearAndRerun(giver, recipient);
        });

        li.append(pair, flagBtn);
        els.resultsList.appendChild(li);
      });
    } else {
      els.btnRunDraw.classList.remove("hidden");
      els.btnRerunDraw.classList.add("hidden");
      els.drawBadge.classList.add("hidden");
      els.resultsArea.classList.add("hidden");
      els.emptyResults.classList.remove("hidden");
    }
  }

  // --- Event Listeners ---

  els.addForm.addEventListener("submit", (e) => {
    e.preventDefault();
    addMember(els.nameInput.value);
  });

  els.btnLoadSample.addEventListener("click", loadSampleFamily);
  els.inputImportJson.addEventListener("change", handleImportFile);

  els.btnClearAll.addEventListener("click", () => {
    if (state.people.length === 0) return;
    state.people = [];
    state.expandedName = null;
    state.pendingImportedDraw = null;
    invalidateDraw();
    saveToStorage();
    render();
    showToast("Cleared family list.");
  });

  els.btnApplyImported.addEventListener("click", applyImportedHistory);
  els.btnDismissBanner.addEventListener("click", () => {
    state.pendingImportedDraw = null;
    render();
  });

  els.btnRunDraw.addEventListener("click", () => runDraw({ isRerun: false }));
  els.btnRerunDraw.addEventListener("click", () => runDraw({ isRerun: true }));
  els.btnCopyResults.addEventListener("click", copyResultsToClipboard);
  els.btnExportJson.addEventListener("click", exportJson);

  els.btnClearHistory.addEventListener("click", () => {
    for (const p of state.people) {
      p.last_year_recipient = null;
    }
    invalidateDraw();
    saveToStorage();
    render();
    showToast("Cleared all last-year flags.");
  });

  // Initialize
  loadFromStorage();
  render();
})();
