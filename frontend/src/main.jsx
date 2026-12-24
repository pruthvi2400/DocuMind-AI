import React, { useEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import {
  ArrowUp,
  ArrowUpRight,
  BookOpen,
  Check,
  ChevronDown,
  CircleHelp,
  Cloud,
  FileText,
  Files,
  HardDrive,
  LoaderCircle,
  Menu,
  MessageSquarePlus,
  Paperclip,
  Plus,
  ShieldCheck,
  Sparkles,
  Trash2,
  UploadCloud,
  X,
} from "lucide-react";
import { Button } from "./components/ui/button";
import Book from "./Book";
import "./style.css";

async function api(path, options) {
  const res = await fetch(path, options);
  if (res.status === 204) return;
  const data = await res.json().catch(() => ({}));
  if (!res.ok)
    throw Error(
      typeof data.detail === "string"
        ? data.detail
        : "Request failed. Check the server and try again.",
    );
  return data;
}

function Mark() {
  return (
    <span className="mark">
      <BookOpen size={22} />
      <Sparkles size={13} />
    </span>
  );
}

function Exchange({ item }) {
  return (
    <article>
      <div className="question">{item.q}</div>
      <div className="byline">
        <Mark /> DocuMind <small>{[item.engine, item.strategy].filter(Boolean).join(" · ")}</small>
      </div>
      <div className="answer">{item.answer}</div>
      {item.notice && <p className="notice">{item.notice}</p>}
      {item.sources.map((s, i) => (
        <details key={i} open={item.engine === "Source search" && i === 0}>
          <summary>
            <FileText size={15} /> Page {s.page}{" "}
            <span>
              <span className="reveal">View source</span>
              <span className="hide-text">Hide source</span>
            </span>
            <ChevronDown size={15} />
          </summary>
          <blockquote>{s.text}</blockquote>
        </details>
      ))}
    </article>
  );
}

function App() {
  const [docs, setDocs] = useState([]);
  const [active, setActive] = useState("");
  const [history, setHistory] = useState({});
  const [cloud, setCloud] = useState(false);
  const [mode, setMode] = useState("local");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState("Opening library");
  const [draft, setDraft] = useState("");
  const [menu, setMenu] = useState(false);
  const [drag, setDrag] = useState(false);
  const input = useRef(null),
    bottom = useRef(null),
    help = useRef(null);
  const doc = docs.find((d) => d.id === active);
  const messages = history[active] || [];

  function select(id) {
    setActive(id);
    setMenu(false);
    setError("");
    setDraft("");
    setMode("local");
  }

  async function run(label, fn) {
    setError("");
    setBusy(label);
    try {
      await fn();
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy("");
    }
  }

  useEffect(() => {
    run("Opening library", async () => {
      const data = await api("/library");
      setCloud(data.cloud);
      setDocs(data.documents);
      if (data.documents.length) select(data.documents[0].id);
    });
  }, []);
  useEffect(() => {
    bottom.current?.scrollIntoView({ block: "end" });
  }, [active, busy, messages.length]);

  function upload(file, sample = false) {
    if (busy || (!file && !sample)) return;
    setMenu(false);
    run("Reading PDF and indexing pages", async () => {
      if (sample) {
        const response = await fetch("/app/Quick%20guide.pdf");
        if (!response.ok) throw Error("Guide PDF unavailable.");
        file = new File([await response.blob()], "Quick guide.pdf", {
          type: "application/pdf",
        });
      }
      if (file.size > 10485760) throw Error("Choose a PDF under 10 MiB.");
      const form = new FormData();
      form.append("file", file);
      const result = await api("/library", { method: "POST", body: form });
      setDocs([result, ...docs.filter((d) => d.id !== result.id)]);
      select(result.id);
    });
  }

  function remove() {
    if (
      !window.confirm(
        "Remove " +
          doc.filename +
          " and its indexed passages from this library? The original PDF stays on disk.",
      )
    )
      return;
    run("Removing document", async () => {
      await api("/library/" + active, { method: "DELETE" });
      const next = docs.filter((d) => d.id !== active);
      setDocs(next);
      setHistory({ ...history, [active]: [] });
      select(next[0]?.id || "");
    });
  }

  function ask(value) {
    const q = value.trim();
    if (!q || !doc || busy) return;
    run("Searching " + doc.filename, async () => {
      setDraft(q);
      const reply = await api("/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          question: q,
          document_id: active,
          mode,
          history: messages.slice(-3).map((turn) => ({
            document_id: active,
            question: turn.q,
            answer: turn.answer.slice(0, 800),
          })),
        }),
      });
      setHistory({ ...history, [active]: [...messages, { q, ...reply }] });
      setDraft("");
    });
  }

  function changeMode(value) {
    if (
      value === "gemini" &&
      !window.confirm(
        "Use Google Gemini for this PDF? Each question sends the full text of a short PDF or selected passages of a long one, plus up to three recent exchanges including earlier local replies.",
      )
    )
      return;
    setMode(value);
  }

  const pick = () => input.current.click();
  return (
    <div
      className="layout"
      onDragOver={(e) => {
        e.preventDefault();
        setDrag(true);
      }}
      onDrop={(e) => {
        e.preventDefault();
        setDrag(false);
        upload(e.dataTransfer.files[0]);
      }}
    >
      <input
        hidden
        type="file"
        accept="application/pdf,.pdf"
        ref={input}
        onChange={(e) => {
          upload(e.target.files[0]);
          e.target.value = "";
        }}
      />
      {drag && (
        <div className="drop" onDragLeave={() => setDrag(false)}>
          Drop your PDF here
        </div>
      )}
      {menu && (
        <button
          className="veil"
          aria-label="Close library"
          onClick={() => setMenu(false)}
        />
      )}
      <aside className={menu ? "show" : ""}>
        <div className="brand">
          <Mark />
          DocuMind <b>AI</b>
          <button
            className="mobile ml-auto"
            onClick={() => setMenu(false)}
            aria-label="Close"
          >
            <X />
          </button>
        </div>
        <Button disabled={!!busy} onClick={pick}>
          <Plus size={18} />
          Upload PDF
        </Button>
        <div className="label">
          Library <span>{docs.length}</span>
        </div>
        <nav>
          {!docs.length && (
            <div className="empty">
              <Files size={26} />
              <strong>No documents yet</strong>
              <p>Uploaded PDFs will appear here.</p>
            </div>
          )}
          {docs.map((d) => (
            <button
              key={d.id}
              className={"doc " + (active === d.id ? "selected" : "")}
              disabled={!!busy}
              onClick={() => select(d.id)}
            >
              <FileText size={19} />
              <div>
                <strong title={d.filename}>{d.filename}</strong>
                <small>
                  {d.page_count} page{d.page_count === 1 ? "" : "s"} ·{" "}
                  {d.chunks} passages
                </small>
              </div>
              {active === d.id && <Check size={16} />}
            </button>
          ))}
        </nav>
        <button className="support" onClick={() => help.current.showModal()}>
          <CircleHelp size={17} /> How it works
        </button>
        <div className="support storage">
          <HardDrive size={17} /> Stored on this device
        </div>
      </aside>
      <main>
        <header>
          <button
            className="mobile"
            aria-label="Open library"
            onClick={() => setMenu(true)}
          >
            <Menu size={21} />
          </button>
          <span className="crumb">{doc?.filename || "Workspace"}</span>
          {doc && (
            <>
              <button
                disabled={!!busy}
                title="New chat"
                aria-label="New chat"
                onClick={() => {
                  setHistory({ ...history, [active]: [] });
                  setDraft("");
                  setError("");
                }}
              >
                <MessageSquarePlus size={18} />
              </button>
              <button
                disabled={!!busy}
                title="Remove document"
                aria-label="Remove document"
                onClick={remove}
              >
                <Trash2 size={17} />
              </button>
            </>
          )}
          <div className="mode">
            {mode === "local" ? <ShieldCheck size={16} /> : <Cloud size={16} />}
            <select
              aria-label="Answer mode"
              disabled={!!busy}
              value={mode}
              onChange={(e) => changeMode(e.target.value)}
            >
              <option value="local">Local AI</option>
              <option value="gemini" disabled={!cloud}>
                {cloud ? "Gemini" : "Gemini · key required"}
              </option>
            </select>
            <ChevronDown size={14} />
          </div>
        </header>
        <section className="scroll">
          {!messages.length ? (
            <div className="welcome">
              <Book />
              <h1>
                {doc ? (
                  "What would you like to know?"
                ) : (
                  <>
                    Ask your <em>documents.</em>
                  </>
                )}
              </h1>
              <p>
                {doc
                  ? "Ask about the selected PDF and open a source to check the original text."
                  : "Upload a PDF to ask questions and get answers with page references."}
              </p>
              {!doc ? (
                <>
                  <button className="upload" onClick={pick} disabled={!!busy}>
                    <span className="uploadicon">
                      <UploadCloud />
                    </span>
                    <span>
                      <strong>
                        Drop a PDF here or <u>browse</u>
                      </strong>
                      <small>Text-based PDF · Up to 10 MiB</small>
                    </span>
                  </button>
                  <button
                    className="sample"
                    disabled={!!busy}
                    onClick={() => upload(null, true)}
                  >
                    Try a sample PDF <ArrowUpRight size={16} />
                  </button>
                </>
              ) : (
                doc.filename === "Quick guide.pdf" && (
                  <div className="suggestions">
                    {[
                      "What is the maximum upload size?",
                      "Where are text and vectors stored?",
                      "What does Gemini mode send to Google?",
                    ].map((q) => (
                      <button key={q} disabled={!!busy} onClick={() => ask(q)}>
                        {q}
                        <ArrowUpRight size={16} />
                      </button>
                    ))}
                  </div>
                )
              )}
            </div>
          ) : (
            <div className="thread">
              {messages.map((item, i) => (
                <Exchange item={item} key={i} />
              ))}
            </div>
          )}
          <div ref={bottom} />
        </section>
        <footer>
          {busy && (
            <div className="status" role="status">
              <LoaderCircle className="animate-spin" size={17} />
              {busy}…
            </div>
          )}
          {error && (
            <div className="error" role="alert">
              {error}
              <button aria-label="Dismiss" onClick={() => setError("")}>
                <X size={16} />
              </button>
            </div>
          )}
          <form
            onSubmit={(e) => {
              e.preventDefault();
              ask(draft);
            }}
          >
            <button
              type="button"
              title="Attach PDF"
              aria-label="Attach PDF"
              onClick={pick}
              disabled={!!busy}
            >
              <Paperclip size={19} />
            </button>
            <textarea
              rows={1}
              aria-label="Question"
              placeholder={
                doc
                  ? "Ask about this document…"
                  : "Upload a PDF to start asking questions…"
              }
              disabled={!doc || !!busy}
              maxLength={500}
              value={draft}
              onChange={(e) => setDraft(e.target.value)}
              onKeyDown={(e) => {
                if (
                  e.key === "Enter" &&
                  !e.shiftKey &&
                  !e.nativeEvent.isComposing
                ) {
                  e.preventDefault();
                  ask(draft);
                }
              }}
            />
            <Button
              type="submit"
              aria-label="Send question"
              disabled={!doc || !draft.trim() || !!busy}
            >
              <ArrowUp size={20} />
            </Button>
          </form>
          <small>
            {mode === "local"
              ? "Local processing on this device"
              : "Gemini receives PDF text, recent chat and your question"}{" "}
            · Check answers against sources
          </small>
        </footer>
      </main>
      <dialog ref={help}>
        <h2>How it works</h2>
        <p>
          Upload a text PDF. Short documents fit in the prompt. Longer ones
            use semantic and keyword search to find supporting passages.
          </p>
          <p>
            Local mode uses Qwen and direct document lookups. Open the page
            references to check facts. Citations can still be incomplete.
          </p>
          <p>
            Each PDF has its own chat. Up to three recent exchanges help with
            follow-up questions. New chat clears this conversation. Refresh
            clears chats, while indexed documents remain on this computer.
          </p>
          <p>
            Gemini requires a key in backend/.env and sends context to Google only
          when selected.{" "}
          <a href="/app/Quick%20guide.pdf" target="_blank" rel="noreferrer">
            Open sample PDF
          </a>
        </p>
        <Button onClick={() => help.current.close()}>Got it</Button>
      </dialog>
    </div>
  );
}

createRoot(document.getElementById("root")).render(<App />);
