import React, { useState, useEffect } from 'react';
import {
  UserCheck,
  Lock,
  ShieldCheck,
  KeyRound,
  CheckCircle2,
  AlertCircle,
  Building,
  Mail,
  User,
  BadgeCheck,
  ExternalLink,
  Copy,
  Check
} from 'lucide-react';
import { api } from '../services/api';
import { User as UserType } from '../types';

export const MyProfilePage: React.FC = () => {
  const [user, setUser] = useState<UserType | null>(null);
  const [loading, setLoading] = useState(true);

  // Password change state
  const [currentPassword, setCurrentPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [pwdLoading, setPwdLoading] = useState(false);
  const [pwdSuccess, setPwdSuccess] = useState<string | null>(null);
  const [pwdError, setPwdError] = useState<string | null>(null);

  // Google / Gmail link state
  const [calStatus, setCalStatus] = useState<any>(null);
  const [feedUrl, setFeedUrl] = useState<string | null>(null);
  const [emailInput, setEmailInput] = useState('');
  const [savingEmail, setSavingEmail] = useState(false);
  const [copiedFeed, setCopiedFeed] = useState(false);
  const [linkFeedback, setLinkFeedback] = useState<string | null>(null);

  const loadProfileAndLinks = async () => {
    try {
      const [u, cs, fu] = await Promise.all([
        api.getCurrentUser(),
        api.getCalendarStatus().catch(() => null),
        api.getCalendarFeedUrl().catch(() => null),
      ]);
      setUser(u);
      setEmailInput(u?.email || '');
      setCalStatus(cs);
      setFeedUrl(fu?.feed_url || null);
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  const handleSaveMyEmail = async (e: React.FormEvent) => {
    e.preventDefault();
    const cleaned = emailInput.trim().toLowerCase();
    if (!cleaned || !cleaned.includes('@')) {
      setLinkFeedback('Please enter a valid email address.');
      return;
    }
    try {
      setSavingEmail(true);
      const res = await api.updateMyEmail(cleaned);
      setLinkFeedback(res.message || `Email ${cleaned} saved & linked!`);
      await loadProfileAndLinks();
    } catch (err: any) {
      setLinkFeedback(err.response?.data?.detail || 'Failed to save email.');
    } finally {
      setSavingEmail(false);
    }
  };

  useEffect(() => {
    loadProfileAndLinks();
  }, []);

  const handleConnectGoogle = async () => {
    try {
      const res = await api.getOAuthConnectUrl();
      if (res.is_demo_mode) {
        setLinkFeedback(
          'Live Google Sign-In requires GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET, and GOOGLE_REDIRECT_URI configured on Render. Meanwhile, you can use the .ics Calendar Feed URL below.'
        );
        return;
      }
      window.location.href = res.oauth_url;
    } catch (err: any) {
      setLinkFeedback(err.response?.data?.detail || 'Failed to start Google connection.');
    }
  };

  const handleDisconnectGoogle = async () => {
    try {
      await api.disconnectCalendar();
      await loadProfileAndLinks();
      setLinkFeedback('Google account disconnected.');
    } catch (err) {
      console.error(err);
    }
  };

  const handleCopyFeed = async () => {
    if (!feedUrl) return;
    try {
      await navigator.clipboard.writeText(feedUrl);
      setCopiedFeed(true);
      setLinkFeedback('Calendar feed URL copied! In Google Calendar: Other calendars (+) → From URL → paste.');
      setTimeout(() => setCopiedFeed(false), 3000);
    } catch {
      window.prompt('Copy this Calendar Feed URL:', feedUrl);
    }
  };

  const handleChangePassword = async (e: React.FormEvent) => {
    e.preventDefault();
    setPwdError(null);
    setPwdSuccess(null);

    if (newPassword !== confirmPassword) {
      setPwdError('New passwords do not match.');
      return;
    }
    if (newPassword.length < 6) {
      setPwdError('New password must be at least 6 characters.');
      return;
    }

    try {
      setPwdLoading(true);
      await api.changePassword(currentPassword, newPassword);
      setPwdSuccess('Password changed successfully.');
      setCurrentPassword('');
      setNewPassword('');
      setConfirmPassword('');
    } catch (err: any) {
      setPwdError(err.response?.data?.detail || 'Failed to change password.');
    } finally {
      setPwdLoading(false);
    }
  };

  if (loading || !user) {
    return (
      <div className="py-20 text-center text-slate-400 text-xs">
        Loading profile...
      </div>
    );
  }

  return (
    <div className="max-w-4xl mx-auto space-y-8 animate-in fade-in duration-200">
      {/* Header */}
      <div className="pb-4 border-b border-slate-200">
        <h1 className="text-2xl font-bold text-slate-900 flex items-center gap-2">
          <UserCheck className="w-7 h-7 text-teal-600" />
          My Profile & Security
        </h1>
        <p className="text-xs text-slate-500 mt-1">
          View your corporate credentials, assignment details, and manage your account password.
        </p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        {/* Left Column: Profile Card */}
        <div className="md:col-span-1 bg-white rounded-2xl border border-slate-200 p-6 shadow-xs text-center space-y-4">
          <div className="w-20 h-20 rounded-full bg-slate-900 text-teal-400 font-extrabold text-2xl flex items-center justify-center mx-auto border-2 border-teal-500/30">
            {user.full_name ? user.full_name[0] : 'U'}
          </div>

          <div>
            <h2 className="text-base font-bold text-slate-900">{user.full_name}</h2>
            <p className="text-xs text-slate-500">{user.email}</p>
          </div>

          <div className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-teal-50 text-teal-700 text-xs font-mono font-bold border border-teal-200">
            <BadgeCheck size={14} />
            {user.employee_id || 'FA-EMP-001'}
          </div>

          <div className="pt-4 border-t border-slate-100 text-left space-y-2.5 text-xs">
            <div className="flex justify-between">
              <span className="text-slate-400">Department:</span>
              <span className="font-semibold text-slate-800">{user.department || 'Execution'}</span>
            </div>
            <div className="flex justify-between">
              <span className="text-slate-400">Designation:</span>
              <span className="font-semibold text-slate-800">{user.designation || 'Team Member'}</span>
            </div>
            <div className="flex justify-between">
              <span className="text-slate-400">Role Level:</span>
              <span className="font-semibold text-slate-800 capitalize">{user.role?.replace('_', ' ')}</span>
            </div>
            <div className="flex justify-between">
              <span className="text-slate-400">Status:</span>
              <span className="px-2 py-0.5 rounded bg-emerald-100 text-emerald-800 font-bold text-[10px] uppercase">
                {user.status || 'Active'}
              </span>
            </div>
          </div>
        </div>

        {/* Right 2 Columns: Gmail/Calendar Link, Change Password & Security Info */}
        <div className="md:col-span-2 space-y-6">
          {/* Connect Gmail & Google Calendar Card */}
          <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-xs space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2 pb-3 border-b border-slate-100">
              <div className="flex items-center gap-2">
                <Mail className="w-5 h-5 text-teal-600" />
                <h3 className="text-sm font-bold text-slate-900">Connect Gmail & Google Calendar</h3>
              </div>
              <span
                className={`px-2 py-0.5 rounded text-[10px] font-bold uppercase ${
                  calStatus?.is_connected
                    ? calStatus?.is_demo_mode
                      ? 'bg-amber-50 text-amber-700 border border-amber-200'
                      : 'bg-emerald-50 text-emerald-700 border border-emerald-200'
                    : 'bg-slate-100 text-slate-600'
                }`}
              >
                {calStatus?.is_connected
                  ? calStatus?.is_demo_mode
                    ? 'Local Sync Mode'
                    : 'Google Linked (Live)'
                  : 'Not Connected'}
              </span>
            </div>

            {linkFeedback && (
              <div className="p-3 bg-amber-50 border border-amber-200 rounded-xl text-xs text-amber-800">
                {linkFeedback}
              </div>
            )}

            <form onSubmit={handleSaveMyEmail} className="flex flex-col sm:flex-row gap-2">
              <input
                type="email"
                required
                value={emailInput}
                onChange={(e) => setEmailInput(e.target.value)}
                placeholder="Enter your email ID (e.g. name@gmail.com)"
                className="flex-1 p-2.5 bg-slate-50 border border-slate-200 rounded-xl text-xs text-slate-800 focus:bg-white focus:outline-none focus:ring-2 focus:ring-teal-500"
              />
              <button
                type="submit"
                disabled={savingEmail}
                className="px-4 py-2.5 bg-slate-900 hover:bg-slate-800 text-white rounded-xl text-xs font-bold transition disabled:opacity-50 whitespace-nowrap"
              >
                {savingEmail ? 'Saving...' : 'Save & Link Email'}
              </button>
            </form>

            <div className="text-xs text-slate-600 space-y-1">
              {calStatus?.is_connected && (
                <div>
                  Linked Calendar Email:{' '}
                  <strong className="text-slate-900">{calStatus.email || user.email}</strong>
                </div>
              )}
              <p className="text-[11px] text-slate-500">
                Save your email once for updates, or sign in with Google below for automatic live Calendar sync.
              </p>
            </div>

            <div className="flex flex-wrap items-center gap-2 pt-1">
              {calStatus?.is_connected && !calStatus?.is_demo_mode ? (
                <button
                  type="button"
                  onClick={handleDisconnectGoogle}
                  className="px-4 py-2 border border-slate-200 text-slate-600 hover:text-rose-600 hover:bg-rose-50 rounded-xl text-xs font-semibold transition"
                >
                  Disconnect Google
                </button>
              ) : (
                <button
                  type="button"
                  onClick={handleConnectGoogle}
                  className="inline-flex items-center gap-1.5 px-4 py-2 bg-teal-600 hover:bg-teal-700 text-white rounded-xl text-xs font-bold transition shadow-xs"
                >
                  <ExternalLink size={13} />
                  Sign in & Connect Google Account
                </button>
              )}

              {feedUrl && (
                <button
                  type="button"
                  onClick={handleCopyFeed}
                  className="inline-flex items-center gap-1.5 px-4 py-2 border border-slate-200 text-slate-700 hover:bg-slate-50 rounded-xl text-xs font-semibold transition"
                >
                  {copiedFeed ? <Check size={13} className="text-emerald-600" /> : <Copy size={13} />}
                  {copiedFeed ? 'Feed URL Copied!' : 'Copy Calendar Feed URL (.ics)'}
                </button>
              )}
            </div>
          </div>

          {/* Change Password Card */}
          <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-xs space-y-5">
            <div className="flex items-center gap-2 pb-3 border-b border-slate-100">
              <Lock className="w-5 h-5 text-teal-600" />
              <h3 className="text-sm font-bold text-slate-900">Change Account Password</h3>
            </div>

            {pwdSuccess && (
              <div className="p-3 bg-emerald-50 border border-emerald-200 rounded-xl flex items-center gap-2 text-xs text-emerald-800 font-medium">
                <CheckCircle2 size={15} className="text-emerald-600 shrink-0" />
                {pwdSuccess}
              </div>
            )}

            {pwdError && (
              <div className="p-3 bg-rose-50 border border-rose-200 rounded-xl flex items-center gap-2 text-xs text-rose-800 font-medium">
                <AlertCircle size={15} className="text-rose-600 shrink-0" />
                {pwdError}
              </div>
            )}

            <form onSubmit={handleChangePassword} className="space-y-4">
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  Current Password
                </label>
                <input
                  type="password"
                  required
                  value={currentPassword}
                  onChange={(e) => setCurrentPassword(e.target.value)}
                  placeholder="Enter your current password"
                  className="w-full p-2.5 bg-slate-50 border border-slate-200 rounded-xl text-xs text-slate-800 focus:bg-white focus:outline-none focus:ring-2 focus:ring-teal-500"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  New Password (min 6 characters)
                </label>
                <input
                  type="password"
                  required
                  value={newPassword}
                  onChange={(e) => setNewPassword(e.target.value)}
                  placeholder="Enter a new strong password"
                  className="w-full p-2.5 bg-slate-50 border border-slate-200 rounded-xl text-xs text-slate-800 focus:bg-white focus:outline-none focus:ring-2 focus:ring-teal-500"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  Confirm New Password
                </label>
                <input
                  type="password"
                  required
                  value={confirmPassword}
                  onChange={(e) => setConfirmPassword(e.target.value)}
                  placeholder="Re-type new password"
                  className="w-full p-2.5 bg-slate-50 border border-slate-200 rounded-xl text-xs text-slate-800 focus:bg-white focus:outline-none focus:ring-2 focus:ring-teal-500"
                />
              </div>

              <div className="pt-2">
                <button
                  type="submit"
                  disabled={pwdLoading}
                  className="px-5 py-2.5 bg-slate-900 hover:bg-slate-800 text-white rounded-xl text-xs font-bold transition shadow-xs disabled:opacity-50 flex items-center gap-2"
                >
                  <KeyRound size={14} />
                  {pwdLoading ? 'Updating Password...' : 'Update Password'}
                </button>
              </div>
            </form>
          </div>

          {/* Security Notice */}
          <div className="bg-slate-50 rounded-xl p-4 border border-slate-200 text-xs text-slate-600 flex items-start gap-3">
            <ShieldCheck className="w-5 h-5 text-teal-600 shrink-0 mt-0.5" />
            <div>
              <span className="font-bold text-slate-800 block">Security Policy & Isolation</span>
              <p className="mt-0.5">
                Your account is protected by role-based data encryption and session isolation. You only have access to tasks assigned to your employee ID. Repeated failed attempts trigger temporary lockout.
              </p>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
