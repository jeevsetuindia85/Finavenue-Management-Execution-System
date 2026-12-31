import React, { useState, useEffect } from 'react';
import {
  Calendar as CalendarIcon,
  RefreshCw,
  ExternalLink,
  CheckCircle2,
  Clock,
  Filter,
  MapPin,
  Tag,
  ShieldCheck,
  Check,
  Copy,
  Download,
  Mail
} from 'lucide-react';
import { CalendarEvent } from '../types';
import { api } from '../services/api';

export const CalendarPage: React.FC = () => {
  const [events, setEvents] = useState<CalendarEvent[]>([]);
  const [status, setStatus] = useState<any>(null);
  const [feedInfo, setFeedInfo] = useState<{ feed_url: string; email?: string } | null>(null);
  const [emailStatus, setEmailStatus] = useState<{ smtp_configured: boolean; recipient_email?: string; message?: string } | null>(null);
  const [testingEmail, setTestingEmail] = useState(false);
  const [copiedFeed, setCopiedFeed] = useState(false);
  const [loading, setLoading] = useState(true);
  const [syncing, setSyncing] = useState(false);
  const [filterType, setFilterType] = useState<string>('all');
  const [syncFeedback, setSyncFeedback] = useState<string | null>(null);

  const fetchCalendar = async () => {
    try {
      setLoading(true);
      const [eventsData, statusData, feedData, emailData] = await Promise.all([
        api.getCalendarEvents(),
        api.getCalendarStatus(),
        api.getCalendarFeedUrl().catch(() => null),
        api.getEmailNotificationStatus().catch(() => null),
      ]);
      setEvents(eventsData);
      setStatus(statusData);
      setFeedInfo(feedData);
      setEmailStatus(emailData);
    } finally {
      setLoading(false);
    }
  };

  const handleCopyFeed = async () => {
    if (!feedInfo?.feed_url) return;
    try {
      await navigator.clipboard.writeText(feedInfo.feed_url);
      setCopiedFeed(true);
      setSyncFeedback('Calendar subscription URL copied! In Google Calendar: Other calendars (+) → From URL → paste it.');
      setTimeout(() => setCopiedFeed(false), 3000);
    } catch {
      window.prompt('Copy this Calendar Subscription URL:', feedInfo.feed_url);
    }
  };

  const handleSendTestEmail = async () => {
    setTestingEmail(true);
    try {
      const res = await api.sendTestEmail();
      setSyncFeedback(res.message || 'Checked email delivery status.');
    } catch (err: any) {
      setSyncFeedback(err.response?.data?.detail || 'Failed to send test email.');
    } finally {
      setTestingEmail(false);
    }
  };

  const buildGoogleCalendarAddUrl = (ev: CalendarEvent) => {
    const fmt = (iso: string) => {
      const dt = new Date(iso);
      const pad = (n: number) => String(n).padStart(2, '0');
      return `${dt.getFullYear()}${pad(dt.getMonth() + 1)}${pad(dt.getDate())}T${pad(dt.getHours())}${pad(dt.getMinutes())}00`;
    };
    const params = new URLSearchParams({
      action: 'TEMPLATE',
      text: ev.title,
      dates: `${fmt(ev.start_time)}/${fmt(ev.end_time)}`,
      details: ev.description || 'Scheduled from Finavenue ExecFlow',
      location: ev.location || '',
    });
    return `https://calendar.google.com/calendar/render?${params.toString()}`;
  };

  const isAdminUser = (() => {
    try {
      const u = JSON.parse(localStorage.getItem('user') || '{}');
      return u?.role === 'admin' || u?.role === 'management';
    } catch {
      return false;
    }
  })();

  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const connected = params.get('connected');
    const emailParam = params.get('email');
    const modeParam = params.get('mode');
    if (connected === 'true') {
      window.history.replaceState({}, '', '/calendar');
      if (modeParam === 'live') {
        setSyncFeedback(`Google Calendar connected live to ${emailParam || 'your Google account'}. Syncing events automatically...`);
        fetchCalendar().then(() => handleSync());
        return;
      }
      setSyncFeedback(`Calendar linked for ${emailParam || 'your account'}.`);
    } else if (connected === 'false') {
      setSyncFeedback(`Failed to connect Google Calendar (${params.get('error') || 'unknown error'}).`);
      window.history.replaceState({}, '', '/calendar');
    }
    fetchCalendar();
  }, []);

  const handleSync = async () => {
    setSyncing(true);
    setSyncFeedback(null);
    try {
      const res = await api.syncCalendar();
      setSyncFeedback(res.message);
      await fetchCalendar();
    } finally {
      setSyncing(false);
    }
  };

  const handleConnect = async () => {
    try {
      const res = await api.getOAuthConnectUrl();
      if (res.is_demo_mode) {
        setSyncFeedback(
          'Live Google Sign-In is not configured on Render yet. Add GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET, and GOOGLE_REDIRECT_URI in Render Environment Variables to enable authenticated Gmail & Google Calendar login.'
        );
      } else {
        window.location.href = res.oauth_url;
      }
    } catch (err) {
      console.error(err);
    }
  };

  const handleDisconnect = async () => {
    try {
      await api.disconnectCalendar();
      await fetchCalendar();
    } catch (err) {
      console.error(err);
    }
  };

  const filteredEvents = events.filter((ev) => {
    if (filterType !== 'all' && ev.entity_type !== filterType) return false;
    return true;
  });

  if (loading) {
    return (
      <div className="p-8 flex justify-center items-center min-h-[50vh]">
        <div className="w-8 h-8 border-3 border-teal-500 border-t-transparent rounded-full animate-spin"></div>
      </div>
    );
  }

  return (
    <div className="p-6 max-w-7xl mx-auto space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-2 border-b border-slate-200">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 tracking-tight flex items-center gap-2">
            Execution Calendar & Google Sync
          </h1>
          <p className="text-sm text-slate-500">
            Unified scheduling for weekly reviews, activity due dates, interviews, and site visits
          </p>
        </div>

        <div className="flex items-center gap-2">
          <button
            onClick={handleSync}
            disabled={syncing}
            className="inline-flex items-center gap-1.5 px-3 py-2 bg-slate-900 text-white rounded-lg text-xs font-semibold hover:bg-slate-800 transition shadow-xs"
          >
            <RefreshCw size={13} className={syncing ? 'animate-spin text-teal-400' : ''} />
            {syncing ? 'Synchronizing...' : 'Sync Calendar Events'}
          </button>
        </div>
      </div>

      {/* Sync Feedback Message */}
      {syncFeedback && (() => {
        const isWarn = /not configured|failed|local sync mode|error/i.test(syncFeedback);
        return (
          <div className={`p-3 rounded-xl text-xs font-medium flex items-center gap-2 animate-in fade-in border ${
            isWarn
              ? 'bg-amber-50 border-amber-200 text-amber-800'
              : 'bg-emerald-50 border-emerald-200 text-emerald-800'
          }`}>
            <CheckCircle2 size={15} className={`${isWarn ? 'text-amber-600' : 'text-emerald-600'} shrink-0`} />
            {syncFeedback}
          </div>
        );
      })()}

      {/* Google Calendar Connection Status Bar */}
      <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-xs flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-xl bg-teal-50 border border-teal-200 flex items-center justify-center text-teal-600 shrink-0">
            <CalendarIcon size={20} />
          </div>
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h3 className="font-bold text-slate-900 text-sm">Google Calendar OAuth Integration</h3>
              <span
                className={`px-2 py-0.5 rounded text-[10px] font-bold uppercase ${
                  status?.is_connected
                    ? status?.is_demo_mode
                      ? 'bg-amber-50 text-amber-700 border border-amber-200'
                      : 'bg-emerald-50 text-emerald-700 border border-emerald-200'
                    : 'bg-slate-100 text-slate-600'
                }`}
              >
                {status?.is_connected
                  ? status?.is_demo_mode
                    ? 'Local Sync Mode'
                    : 'Connected & Live'
                  : 'Not Connected'}
              </span>
            </div>
            <div className="text-xs text-slate-600 mt-1 flex flex-wrap items-center gap-x-3 gap-y-1">
              {status?.is_connected ? (
                <>
                  <span>
                    Linked Email:{' '}
                    <strong className="text-slate-900 font-semibold">
                      {status.email || status.calendar_id || 'Unknown'}
                    </strong>
                  </span>
                  <span className="text-slate-400">•</span>
                  <span className="text-slate-500">
                    Last sync: {status.last_sync_at ? new Date(status.last_sync_at).toLocaleString() : 'Just now'}
                  </span>
                </>
              ) : (
                <span className="text-slate-500">
                  Connect your corporate Google account to sync review cadences, milestones, and interview panels.
                </span>
              )}
            </div>
            {status?.is_connected && status?.is_demo_mode && (
              <p className="text-[11px] text-amber-700 mt-1">
                Note: Live Google Calendar push requires <code>GOOGLE_CLIENT_ID</code>, <code>GOOGLE_CLIENT_SECRET</code>, and <code>GOOGLE_REDIRECT_URI</code> configured on Render.
              </p>
            )}
          </div>
        </div>

        <div className="flex items-center gap-2">
          {status?.is_connected ? (
            <button
              onClick={handleDisconnect}
              className="px-3 py-1.5 border border-slate-200 text-slate-600 hover:text-rose-600 hover:bg-rose-50 rounded-lg text-xs font-semibold transition"
            >
              Disconnect
            </button>
          ) : (
            <button
              onClick={handleConnect}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 bg-teal-600 text-white rounded-lg text-xs font-semibold hover:bg-teal-700 transition"
            >
              <ExternalLink size={13} />
              Connect Google Account
            </button>
          )}
        </div>
      </div>

      {/* Live .ics Calendar Subscription & Email Notification Bar */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-xs flex flex-col justify-between gap-3">
          <div>
            <h4 className="font-bold text-slate-900 text-xs flex items-center gap-1.5">
              <CalendarIcon size={14} className="text-teal-600" />
              Direct Google Calendar Subscription (.ics Feed — Works Immediately)
            </h4>
            <p className="text-[11px] text-slate-500 mt-1">
              In <strong>Google Calendar</strong>, click <strong>+</strong> next to <em>Other calendars</em> → <em>From URL</em> and paste your personal feed URL to view all tasks & reviews directly inside Google Calendar.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <button
              onClick={handleCopyFeed}
              disabled={!feedInfo?.feed_url}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 bg-slate-900 text-white rounded-lg text-xs font-semibold hover:bg-slate-800 transition disabled:opacity-50"
            >
              {copiedFeed ? <Check size={12} className="text-emerald-400" /> : <Copy size={12} />}
              {copiedFeed ? 'Copied!' : 'Copy Google Feed URL'}
            </button>
            {feedInfo?.feed_url && (
              <a
                href={feedInfo.feed_url}
                download="execflow-calendar.ics"
                className="inline-flex items-center gap-1.5 px-3 py-1.5 border border-slate-200 text-slate-700 hover:bg-slate-50 rounded-lg text-xs font-semibold transition"
              >
                <Download size={12} />
                Download .ics
              </a>
            )}
          </div>
        </div>

        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-xs flex flex-col justify-between gap-3">
          <div>
            <div className="flex items-center gap-2">
              <h4 className="font-bold text-slate-900 text-xs flex items-center gap-1.5">
                <Mail size={14} className="text-teal-600" />
                Email Notification Delivery
              </h4>
              <span
                className={`px-2 py-0.5 rounded text-[10px] font-bold uppercase ${
                  emailStatus?.smtp_configured
                    ? 'bg-emerald-50 text-emerald-700 border border-emerald-200'
                    : 'bg-slate-100 text-slate-600 border border-slate-200'
                }`}
              >
                {emailStatus?.smtp_configured ? 'Active' : isAdminUser ? 'Admin Setup Pending' : 'Email Linked'}
              </span>
            </div>
            <p className="text-[11px] text-slate-500 mt-1">
              {emailStatus?.smtp_configured
                ? `Alerts will be emailed to ${emailStatus.recipient_email}.`
                : isAdminUser
                ? 'One-time company setup: add SMTP_HOST, SMTP_PORT, SMTP_USER, and SMTP_PASSWORD on Render once—all team members receive emails automatically.'
                : `Your email (${emailStatus?.recipient_email || status?.email || 'linked email'}) is saved for updates and portal notifications.`}
            </p>
          </div>
          {isAdminUser && (
            <div>
              <button
                onClick={handleSendTestEmail}
                disabled={testingEmail}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 border border-slate-200 text-slate-700 hover:bg-slate-50 rounded-lg text-xs font-semibold transition disabled:opacity-50"
              >
                <Mail size={12} />
                {testingEmail ? 'Checking...' : 'Send Test Email'}
              </button>
            </div>
          )}
        </div>
      </div>

      {/* Calendar Controls & Events List */}
      <div className="space-y-3">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 bg-white p-3 rounded-xl border border-slate-200 shadow-xs">
          <div className="flex items-center gap-1 overflow-x-auto text-xs font-medium">
            {[
              { id: 'all', label: 'All Scheduled Items' },
              { id: 'review', label: 'Weekly Reviews' },
              { id: 'activity', label: 'Activities' },
              { id: 'interview', label: 'Interviews' },
              { id: 'conference', label: 'Conferences' },
              { id: 'site_visit', label: 'Site Visits' },
            ].map((t) => (
              <button
                key={t.id}
                onClick={() => setFilterType(t.id)}
                className={`px-3 py-1.5 rounded-lg transition whitespace-nowrap ${
                  filterType === t.id
                    ? 'bg-slate-900 text-white font-semibold'
                    : 'text-slate-600 hover:bg-slate-100'
                }`}
              >
                {t.label}
              </button>
            ))}
          </div>
          <span className="text-xs text-slate-400 tabular-nums">
            Showing {filteredEvents.length} synchronized items
          </span>
        </div>

        {/* Schedule Stream */}
        <div className="bg-white rounded-xl border border-slate-200 divide-y divide-slate-100 overflow-hidden shadow-xs">
          {filteredEvents.length === 0 ? (
            <div className="p-12 text-center text-xs text-slate-400">
              No calendar events found for this filter.
            </div>
          ) : (
            filteredEvents.map((ev) => {
              const d = new Date(ev.start_time);
              const dateStr = d.toLocaleDateString('en-US', { weekday: 'short', month: 'short', day: 'numeric' });
              const timeStr = d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });

              let typeColor = 'bg-slate-100 text-slate-700';
              if (ev.entity_type === 'review') typeColor = 'bg-teal-50 text-teal-700 border border-teal-200';
              if (ev.entity_type === 'conference') typeColor = 'bg-purple-50 text-purple-700 border border-purple-200';
              if (ev.entity_type === 'site_visit') typeColor = 'bg-sky-50 text-sky-700 border border-sky-200';

              return (
                <div key={ev.id} className="p-4 hover:bg-slate-50 transition flex items-center justify-between text-xs">
                  <div className="flex items-center gap-4">
                    <div className="text-center w-20 shrink-0 py-1 bg-slate-50 rounded-lg border border-slate-100">
                      <span className="font-bold text-slate-900 block text-xs">{dateStr}</span>
                      <span className="text-[10px] text-slate-400 tabular-nums">{timeStr}</span>
                    </div>

                    <div>
                      <div className="flex items-center gap-2">
                        <span className={`px-2 py-0.5 rounded text-[10px] font-bold uppercase ${typeColor}`}>
                          {ev.entity_type.replace('_', ' ')}
                        </span>
                        <h4 className="font-bold text-slate-900 text-sm">{ev.title}</h4>
                      </div>
                      {ev.description && <p className="text-xs text-slate-500 mt-1">{ev.description}</p>}
                      {ev.location && (
                        <span className="text-[11px] text-slate-400 flex items-center gap-1 mt-1">
                          <MapPin size={11} /> {ev.location}
                        </span>
                      )}
                    </div>
                  </div>

                  <div className="flex items-center gap-2 shrink-0">
                    <a
                      href={buildGoogleCalendarAddUrl(ev)}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="text-[11px] font-semibold text-teal-700 bg-white border border-slate-200 hover:bg-teal-50 hover:border-teal-200 px-2 py-0.5 rounded flex items-center gap-1 transition"
                      title="Add this event directly to your Google Calendar"
                    >
                      <ExternalLink size={10} /> + Google
                    </a>
                    {status?.is_connected && !status?.is_demo_mode ? (
                      <span className="text-[11px] font-semibold text-emerald-600 bg-emerald-50 px-2 py-0.5 rounded flex items-center gap-1">
                        <Check size={11} /> Synced
                      </span>
                    ) : (
                      <span className="text-[11px] font-semibold text-amber-700 bg-amber-50 border border-amber-200 px-2 py-0.5 rounded">
                        Local Only
                      </span>
                    )}
                  </div>
                </div>
              );
            })
          )}
        </div>
      </div>
    </div>
  );
};
