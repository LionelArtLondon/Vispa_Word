(function () {
  const page = document.getElementById("page");
  let originalZip = null;
  let checker = null;
  let issues = [];
  let issueIndex = 0;
  let currentSuggestion = "";

  function loadChecker() {
    if (checker || !window.VispaAndroid || typeof nspell !== "function") return;
    const aff = window.VispaAndroid.readAsset("language/fr-FR/fr_FR.aff") || "";
    const dic = window.VispaAndroid.readAsset("language/fr-FR/fr_FR.dic") || "";
    if (!aff || !dic) return;
    checker = nspell(aff, dic);
  }

  function newDoc() {
    originalZip = null;
    page.innerHTML = "<p style='text-align:left'><br></p>";
  }

  function align(value) {
    const command = value === "justify" ? "justifyFull" : "justify" + value.charAt(0).toUpperCase() + value.slice(1);
    document.execCommand(command);
  }

  function paragraphsFromXml(xml) {
    const parser = new DOMParser();
    const doc = parser.parseFromString(xml, "application/xml");
    const nodes = doc.getElementsByTagName("w:p");
    const html = [];
    for (let i = 0; i < nodes.length; i++) {
      const p = nodes[i];
      let align = "left";
      const jc = p.getElementsByTagName("w:jc")[0];
      if (jc) {
        const val = jc.getAttribute("w:val") || "left";
        align = val === "both" ? "justify" : val;
      }
      let text = "";
      const texts = p.getElementsByTagName("w:t");
      for (let t = 0; t < texts.length; t++) text += texts[t].textContent || "";
      const runs = p.getElementsByTagName("w:r");
      let inner = "";
      if (runs.length) {
        for (let r = 0; r < runs.length; r++) {
          const run = runs[r];
          let chunk = "";
          const ts = run.getElementsByTagName("w:t");
          for (let t = 0; t < ts.length; t++) chunk += ts[t].textContent || "";
          chunk = escapeHtml(chunk);
          const rpr = run.getElementsByTagName("w:rPr")[0];
          if (rpr) {
            if (rpr.getElementsByTagName("w:b").length) chunk = "<b>" + chunk + "</b>";
            if (rpr.getElementsByTagName("w:i").length) chunk = "<i>" + chunk + "</i>";
            if (rpr.getElementsByTagName("w:u").length) chunk = "<u>" + chunk + "</u>";
          }
          inner += chunk;
        }
      } else {
        inner = escapeHtml(text);
      }
      html.push("<p style='text-align:" + align + "'>" + (inner || "<br>") + "</p>");
    }
    return html.join("") || "<p><br></p>";
  }

  function escapeHtml(text) {
    return String(text).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
  }

  async function openBase64(base64) {
    const binary = Uint8Array.from(atob(base64), (c) => c.charCodeAt(0));
    originalZip = binary;
    const zip = await JSZip.loadAsync(binary);
    const xmlFile = zip.file("word/document.xml");
    const xml = xmlFile ? await xmlFile.async("string") : "";
    page.innerHTML = paragraphsFromXml(xml);
    page.setAttribute("contenteditable", "true");
    page.focus();
  }

  function collectParagraphs() {
    const nodes = page.querySelectorAll("p");
    if (!nodes.length) {
      return [{ text: page.innerText.replace(/\n$/, ""), align: "left", html: page.innerHTML }];
    }
    return Array.from(nodes).map((p) => ({
      text: p.innerText.replace(/\n$/, ""),
      align: p.style.textAlign || "left",
      html: p.innerHTML,
    }));
  }

  function runsFromHtml(html) {
    const wrap = document.createElement("div");
    wrap.innerHTML = html;
    const runs = [];
    function walk(node, style) {
      if (node.nodeType === Node.TEXT_NODE) {
        if (node.textContent) runs.push({ text: node.textContent, bold: style.bold, italic: style.italic, underline: style.underline });
        return;
      }
      if (node.nodeType !== Node.ELEMENT_NODE) return;
      const next = {
        bold: style.bold || node.tagName === "B" || node.tagName === "STRONG",
        italic: style.italic || node.tagName === "I" || node.tagName === "EM",
        underline: style.underline || node.tagName === "U",
      };
      Array.from(node.childNodes).forEach((child) => walk(child, next));
    }
    walk(wrap, { bold: false, italic: false, underline: false });
    if (!runs.length) runs.push({ text: "", bold: false, italic: false, underline: false });
    return runs;
  }

  function rebuildDocumentXml(paragraphs) {
    const body = paragraphs.map((p) => {
      const jc = p.align === "justify" ? "both" : p.align;
      const runs = runsFromHtml(p.html).map((run) => {
        let rpr = "";
        if (run.bold || run.italic || run.underline) {
          rpr = "<w:rPr>" + (run.bold ? "<w:b/>" : "") + (run.italic ? "<w:i/>" : "") + (run.underline ? "<w:u w:val='single'/>" : "") + "</w:rPr>";
        }
        return "<w:r>" + rpr + "<w:t xml:space='preserve'>" + escapeHtml(run.text) + "</w:t></w:r>";
      }).join("");
      return "<w:p><w:pPr><w:jc w:val='" + jc + "'/></w:pPr>" + runs + "</w:p>";
    }).join("");
    return "<?xml version='1.0' encoding='UTF-8' standalone='yes'?>" +
      "<w:document xmlns:w='http://schemas.openxmlformats.org/wordprocessingml/2006/main'>" +
      "<w:body>" + body + "<w:sectPr/></w:body></w:document>";
  }

  async function save() {
    const xml = rebuildDocumentXml(collectParagraphs());
    let blob;
    if (originalZip) {
      const zip = await JSZip.loadAsync(originalZip);
      const originalXml = zip.file("word/document.xml") ? await zip.file("word/document.xml").async("string") : "";
      zip.file("word/document.xml", xmlKeepSectPr(originalXml, xml));
      blob = await zip.generateAsync({ type: "blob" });
    } else {
      blob = await minimalDocx(xml);
    }
    const base64 = await blobToBase64(blob);
    if (window.VispaAndroid) window.VispaAndroid.saveDocx(base64);
  }

  function xmlKeepSectPr(original, rebuilt) {
    if (!original) return rebuilt;
    const match = original.match(/<w:sectPr[\s\S]*?<\/w:sectPr>/);
    if (!match) return rebuilt;
    return rebuilt.replace("<w:sectPr/>", match[0]);
  }

  async function minimalDocx(xml) {
    const zip = new JSZip();
    zip.file("[Content_Types].xml",
      "<?xml version='1.0'?><Types xmlns='http://schemas.openxmlformats.org/package/2006/content-types'>" +
      "<Default Extension='rels' ContentType='application/vnd.openxmlformats-package.relationships+xml'/>" +
      "<Default Extension='xml' ContentType='application/xml'/>" +
      "<Override PartName='/word/document.xml' ContentType='application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml'/>" +
      "</Types>");
    zip.file("_rels/.rels",
      "<?xml version='1.0'?><Relationships xmlns='http://schemas.openxmlformats.org/package/2006/relationships'>" +
      "<Relationship Id='rId1' Type='http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument' Target='word/document.xml'/>" +
      "</Relationships>");
    zip.file("word/document.xml", xml);
    return zip.generateAsync({ type: "blob" });
  }

  function blobToBase64(blob) {
    return blob.arrayBuffer().then((buffer) => {
      let binary = "";
      const bytes = new Uint8Array(buffer);
      bytes.forEach((b) => { binary += String.fromCharCode(b); });
      return btoa(binary);
    });
  }

  function words(text) {
    return text.match(/[A-Za-zÀ-ÿ']+/g) || [];
  }

  function spell() {
    loadChecker();
    const text = page.innerText;
    issues = [];
    words(text).forEach((word) => {
      if (!checker) return;
      if (!checker.correct(word) && !checker.correct(word.toLowerCase())) issues.push(word);
    });
    issueIndex = 0;
    showIssue();
    document.getElementById("spell").hidden = false;
  }

  function showIssue() {
    const box = document.getElementById("spell-word");
    const list = document.getElementById("spell-suggestions");
    list.innerHTML = "";
    if (!checker) {
      box.textContent = "Le dictionnaire Hunspell hors ligne n'a pas pu être chargé.";
      return;
    }
    if (issueIndex >= issues.length) {
      box.textContent = "Aucune autre faute détectée.";
      return;
    }
    const word = issues[issueIndex];
    box.textContent = "Mot inconnu : " + word;
    (checker.suggest(word) || []).slice(0, 8).forEach((item) => {
      const button = document.createElement("button");
      button.textContent = item;
      button.onclick = () => { currentSuggestion = item; };
      list.appendChild(button);
    });
  }

  function replaceSuggestion() {
    if (!currentSuggestion || issueIndex >= issues.length) return;
    page.innerHTML = page.innerHTML.replace(issues[issueIndex], currentSuggestion);
    issueIndex += 1;
    currentSuggestion = "";
    showIssue();
  }

  function ignoreSuggestion() {
    issueIndex += 1;
    showIssue();
  }

  function closeSpell() {
    document.getElementById("spell").hidden = true;
  }

  function exportPdf() {
    window.print();
  }

  function openPicker() {
    if (window.VispaAndroid) window.VispaAndroid.pickDocx();
  }

  window.VispaWord = {
    newDoc, align, openBase64, save, spell, replaceSuggestion, ignoreSuggestion, closeSpell, exportPdf, openPicker,
  };
  loadChecker();
  newDoc();
})();
