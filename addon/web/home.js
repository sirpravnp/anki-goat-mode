(data => {
  const table = document.querySelector("center > table");
  if (!table) return;
  const make = (cls, text) => {
    const el = document.createElement("div");
    el.className = cls;
    el.textContent = text;
    return el;
  };
  const keep = new Set(data.keep), fixed = new Set(data.fixed), pinned = new Set(data.pinned);
  const rows = [...table.querySelectorAll("tr.deck")];
  rows.filter(r => !fixed.has(r.id) && (pinned.has(r.id) || !keep.has(r.id))).forEach(r => {
    const b = document.createElement("button");
    b.className = "ak-more ak-pin";
    b.textContent = pinned.has(r.id) ? "\u2212" : "+";
    b.title = pinned.has(r.id) ? "Remove from main screen" : "Add to main screen";
    b.setAttribute("aria-label", b.title);
    b.onclick = e => { e.stopPropagation(); pycmd("ak_pin:" + r.id); };
    r.cells[0].appendChild(b);
  });
  table.before(make("ak-label", "Decks"));
  table.after(make("ak-time", data.estimate));
  const center = table.parentElement;
  // a new greeting each time the home screen is drawn
  const hour = new Date().getHours();
  const time = hour < 5 ? "Up late" : hour < 12 ? "Good morning" : hour < 18 ? "Good afternoon" : "Good evening";
  const turn = Number(sessionStorage.getItem("akHello") ?? Math.floor(Math.random() * 1000)) + 1;
  sessionStorage.setItem("akHello", String(turn));
  if (data.greetings.length) {
    let line = data.greetings[turn % data.greetings.length].replace("{time}", time);
    if (data.name) line = line.endsWith("?") ? line.slice(0, -1) + ", " + data.name + "?" : line + ", " + data.name;
    const hello = make("ak-hello", "");
    hello.setAttribute("role", "heading");
    hello.innerHTML = data.mascot;
    hello.append(line);
    center.prepend(hello);
    hello.querySelector("svg")?.classList.add("ak-mood-" + data.mood);
    if (data.day) hello.after(make("ak-day", data.day));
  }
  const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
  // entrance effects play once per Anki session, not on every redraw
  const first = !sessionStorage.getItem("akSeen");
  sessionStorage.setItem("akSeen", "1");

  const bar = make("ak-bar", "");
  const fill = document.createElement("i");
  bar.setAttribute("role", "progressbar");
  bar.setAttribute("aria-label", "Cards done today");
  bar.setAttribute("aria-valuenow", Math.round(data.done * 100));
  fill.style.transform = "scaleX(" + data.done + ")";
  bar.appendChild(fill);
  table.before(bar, make("ak-done", Math.round(data.done * 100) + "% of today's cards done"));

  const glide = make("ak-glide", "");
  center.appendChild(glide);
  rows.forEach(r => r.addEventListener("mouseenter", () => {
    const box = r.getBoundingClientRect();
    glide.style.height = box.height + "px";
    glide.style.width = box.width + "px";
    glide.style.left = (box.left - center.getBoundingClientRect().left) + "px";
    glide.style.transform = "translateY(" + (box.top - center.getBoundingClientRect().top) + "px)";
    glide.style.opacity = "1";
  }));
  table.addEventListener("mouseleave", () => { glide.style.opacity = "0"; });

  if (first) {
    rows.forEach((r, i) => { r.style.setProperty("--i", i); r.classList.add("ak-enter"); });
    fill.classList.add("ak-grow");
    if (!still) rows.forEach(r => [...r.cells].forEach(cell => {
      const leaf = cell.querySelector("span") || cell;
      const end = Number(leaf.textContent.trim());
      if (leaf.children.length || !Number.isInteger(end) || end <= 0) return;
      const start = performance.now();
      const step = t => {
        const k = Math.min(1, Math.max(0, t - start) / 450);
        leaf.textContent = Math.round(end * (1 - (1 - k) ** 3));
        if (k < 1) requestAnimationFrame(step);
      };
      leaf.textContent = "0";
      requestAnimationFrame(step);
    }));
  }

  const others = rows.filter(r => !keep.has(r.id));
  if (!others.length) return;
  const toggle = table.insertRow(-1);
  const cell = toggle.insertCell();
  cell.colSpan = 10;
  cell.innerHTML = '<button class="ak-more"></button>';
  const button = cell.firstChild;
  let open = sessionStorage.getItem("akOpen") === "1";
  const draw = () => {
    others.forEach(r => r.style.display = open ? "" : "none");
    button.textContent = "Other decks " + (open ? "\u25b4" : "\u25be");
    button.setAttribute("aria-expanded", open);
  };
  button.onclick = () => {
    others.forEach((r, i) => { r.style.setProperty("--i", i); r.classList.toggle("ak-enter", !open); });
    glide.style.opacity = "0";
    open = !open; sessionStorage.setItem("akOpen", open ? "1" : "0"); draw(); };
  const body = toggle.parentNode;
  body.appendChild(toggle);
  others.forEach(r => body.appendChild(r));
  draw();
})(window.akData);
