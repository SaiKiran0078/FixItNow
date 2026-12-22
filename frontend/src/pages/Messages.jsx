import { useCallback, useEffect, useRef, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { api, errorMessage } from "../lib/api.js";
import { useAuth } from "../context/auth.jsx";
import { useTitle } from "../hooks/hooks.js";
import Icon from "../components/Icon.jsx";
import { EmptyState, ErrorState } from "../components/States.jsx";
import { formatDate } from "../lib/format.js";

export default function Messages() {
  const { user } = useAuth();
  const [searchParams] = useSearchParams();
  const bookingId = searchParams.get("bookingId");
  useTitle("Messages");
  const [conversations, setConversations] = useState([]);
  const [selectedId, setSelectedId] = useState(null);
  const [messages, setMessages] = useState([]);
  const [text, setText] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [sending, setSending] = useState(false);
  const [starting, setStarting] = useState(false);
  const bottomRef = useRef(null);
  const newestIdRef = useRef(0);
  useEffect(() => { newestIdRef.current = messages.reduce((max, message) => Math.max(max, message.id), 0); }, [messages]);

  const loadConversations = useCallback(async () => {
    const result = await api.get("/conversations");
    setConversations(result.conversations || []);
    return result.conversations || [];
  }, []);

  useEffect(() => {
    let active = true;
    (async () => {
      setLoading(true);
      try {
        if (bookingId) {
          setStarting(true);
          const opened = await api.post(`/bookings/${bookingId}/conversation`);
          if (active) setSelectedId(opened.conversationId);
        }
        const rows = await loadConversations();
        if (active && !bookingId && !selectedId && rows.length) setSelectedId(rows[0].id);
      } catch (e) { if (active) setError(errorMessage(e)); }
      finally { if (active) { setLoading(false); setStarting(false); } }
    })();
    return () => { active = false; };
  }, [bookingId, loadConversations]);

  const loadMessages = useCallback(async (initial = false) => {
    if (!selectedId) return;
    try {
      const result = await api.get(`/conversations/${selectedId}/messages`, initial ? {} : { afterId: newestIdRef.current });
      setMessages((current) => {
        const combined = initial ? result.messages || [] : [...current, ...(result.messages || [])];
        const unique = new Map(combined.map((message) => [message.id, message]));
        return [...unique.values()].sort((a, b) => a.id - b.id);
      });
      loadConversations().catch(() => {});
      setError("");
    } catch (e) { setError(errorMessage(e)); }
  }, [selectedId, loadConversations]);

  useEffect(() => {
    setMessages([]);
    if (!selectedId) return undefined;
    loadMessages(true);
    const timer = window.setInterval(() => {
      if (document.visibilityState === "visible") loadMessages(false);
    }, 6500);
    return () => window.clearInterval(timer);
    // Re-run only when the selected conversation changes. Polling reads newestId from the callback ref below.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selectedId]);

  useEffect(() => { bottomRef.current?.scrollIntoView({ behavior: "smooth", block: "end" }); }, [messages.length]);

  async function send(event) {
    event.preventDefault();
    const body = text.trim();
    if (!body || !selectedId || sending) return;
    setSending(true);
    try {
      const result = await api.post(`/conversations/${selectedId}/messages`, { body });
      setMessages((current) => [...current, result.message]);
      setText("");
      loadConversations().catch(() => {});
    } catch (e) { setError(errorMessage(e)); }
    finally { setSending(false); }
  }

  const selected = conversations.find((conversation) => conversation.id === selectedId);
  if (loading || starting) return <div className="card empty"><Icon name="message-circle" size={28}/><p className="muted">Opening your booking conversation…</p></div>;

  return (
    <section className="messages-page stack">
      <div className="page-head"><div><p className="eyebrow">BOOKING COMMUNICATION</p><h1>Messages</h1><p className="muted">Keep service conversations connected to their booking.</p></div><Link className="btn btn-outline btn-sm" to="/bookings">View bookings</Link></div>
      {error && <div className="alert error" role="alert">{error}</div>}
      <div className="messages-layout card">
        <aside className="conversation-list" aria-label="Conversations">
          <h2>Conversations</h2>
          {conversations.length === 0 && <p className="muted small">After a professional confirms a booking, you can message them here.</p>}
          {conversations.map((conversation) => (
            <button key={conversation.id} type="button" className={`conversation-item ${selectedId === conversation.id ? "active" : ""}`} onClick={() => { setSelectedId(conversation.id); setError(""); }}>
              <span className="conversation-avatar"><Icon name={conversation.otherRole === "provider" ? "wrench" : "user-round"}/></span>
              <span className="conversation-copy"><b>{conversation.otherName}</b><small>Booking #{conversation.bookingId} · {formatDate(conversation.date)}</small><span className="muted tiny clamp">{conversation.lastMessage || "No messages yet"}</span></span>
              {conversation.unread > 0 && <span className="conversation-unread">{conversation.unread}</span>}
            </button>
          ))}
        </aside>
        <div className="conversation-thread">
          {!selected ? <EmptyState icon="messages-square" title="Choose a conversation">Your confirmed service conversations will appear here.</EmptyState> : <>
            <header className="thread-head"><div><b>{selected.otherName}</b><p className="muted tiny">Booking #{selected.bookingId} · {selected.bookingStatus}</p></div><Link className="btn btn-ghost btn-sm" to={`/bookings/${selected.bookingId}/track`}>Track job</Link></header>
            <div className="message-list" aria-live="polite">
              {messages.length === 0 && <p className="muted small center">Start the conversation with a helpful service detail.</p>}
              {messages.map((message) => <div key={message.id} className={`message-bubble ${message.mine ? "mine" : "theirs"}`}><p>{message.body}</p><small>{new Date(message.createdAt).toLocaleString("en-IN", { dateStyle: "short", timeStyle: "short" })}</small></div>)}
              <div ref={bottomRef}/>
            </div>
            <form className="message-compose" onSubmit={send}><label className="sr-only" htmlFor="message-body">Your message</label><textarea id="message-body" rows={2} maxLength={2000} value={text} onChange={(event) => setText(event.target.value)} placeholder="Write a message…" required/><button className="btn btn-accent" disabled={sending || !text.trim()}><Icon name="send" size={16}/> Send</button></form>
          </>}
        </div>
      </div>
    </section>
  );
}
