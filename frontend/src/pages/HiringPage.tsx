import React, { useState, useEffect } from 'react';
import {
  UserPlus,
  Building,
  PhoneCall,
  Calendar,
  Users,
  Plus,
  Clock,
  CheckCircle2,
  AlertTriangle,
  ArrowRight,
  Filter,
  FileText,
  Briefcase,
  Upload,
  Sparkles,
  ExternalLink,
  ShieldCheck,
  BellRing,
  IndianRupee
} from 'lucide-react';
import {
  HiringAgency,
  Candidate,
  ProfessionalReference,
  Conference,
  HiringSummary,
  User
} from '../types';
import { api } from '../services/api';

export const HiringPage: React.FC = () => {
  const [currentUser, setCurrentUser] = useState<User | null>(null);
  const [summary, setSummary] = useState<HiringSummary | null>(null);
  const [agencies, setAgencies] = useState<HiringAgency[]>([]);
  const [candidates, setCandidates] = useState<Candidate[]>([]);
  const [references, setReferences] = useState<ProfessionalReference[]>([]);
  const [conferences, setConferences] = useState<Conference[]>([]);
  const [loading, setLoading] = useState(true);

  // Active section tab
  const [section, setSection] = useState<'pipeline' | 'agencies' | 'references' | 'conferences'>('pipeline');
  const [positionFilter, setPositionFilter] = useState<string>('all');

  // Step-by-step workflow modals
  const [salaryModal, setSalaryModal] = useState<{
    candidate: Candidate;
    targetStage: string;
    expected_compensation: string;
  } | null>(null);
  const [interviewModal, setInterviewModal] = useState<{
    candidate: Candidate;
    interview_date: string;
    interview_time: string;
    panel: string;
    feedback: string;
  } | null>(null);
  const [decisionModal, setDecisionModal] = useState<{
    candidate: Candidate;
    decision: 'selected' | 'on_hold' | 'rejected';
    feedback: string;
  } | null>(null);
  const [workflowSubmitting, setWorkflowSubmitting] = useState(false);

  // Modals
  const [showAgencyModal, setShowAgencyModal] = useState(false);
  const [showCandidateModal, setShowCandidateModal] = useState(false);
  const [showRefModal, setShowRefModal] = useState(false);
  const [showConfModal, setShowConfModal] = useState(false);

  // Form states
  const [newAgency, setNewAgency] = useState({
    name: '',
    contact_person: '',
    contact_email: '',
    contact_phone: '',
    position_assigned: 'Senior Analyst',
    target_cvs: 10,
    status: 'active',
  });

  const [newCandidate, setNewCandidate] = useState({
    full_name: '',
    email: '',
    phone: '',
    position: 'Senior Analyst',
    source_type: 'agency',
    current_stage: 'cv_received',
    expected_compensation: '',
    remarks: '',
    cv_filename: '',
    cv_url: '',
  });
  const [cvParsing, setCvParsing] = useState(false);
  const [cvStatus, setCvStatus] = useState<{ type: 'success' | 'error'; message: string } | null>(null);

  const [newRef, setNewRef] = useState({
    contact_person: '',
    company_background: '',
    potential_candidate_name: '',
    role_fit: 'Senior Analyst',
    outcome: '',
    followup_date: '',
  });

  const [newConf, setNewConf] = useState({
    name: '',
    event_date: '',
    location: '',
    attendance_status: 'planned',
    people_met: '',
    relevance_notes: '',
  });

  const fetchData = async () => {
    try {
      setLoading(true);
      const [meData, sumData, agData, candData, refData, confData] = await Promise.all([
        api.getCurrentUser().catch(() => null),
        api.getHiringSummary(),
        api.getAgencies(),
        api.getCandidates(),
        api.getReferences(),
        api.getConferences(),
      ]);
      if (meData) setCurrentUser(meData);
      setSummary(sumData);
      setAgencies(agData);
      setCandidates(candData);
      setReferences(refData);
      setConferences(confData);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchData();
  }, []);

  const handleCreateAgency = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await api.createAgency(newAgency as any);
      setShowAgencyModal(false);
      setNewAgency({ name: '', contact_person: '', contact_email: '', contact_phone: '', position_assigned: 'Senior Analyst', target_cvs: 10, status: 'active' });
      await fetchData();
    } catch (err) {
      console.error(err);
    }
  };

  const openCandidateModal = () => {
    setCvStatus(null);
    setShowCandidateModal(true);
  };

  const handleCvFileUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setCvParsing(true);
    setCvStatus(null);
    try {
      const parsed = await api.parseCandidateCV(file);
      setNewCandidate((prev) => ({
        ...prev,
        full_name: parsed.full_name || prev.full_name,
        email: parsed.email || prev.email,
        phone: parsed.phone || prev.phone,
        expected_compensation: parsed.expected_compensation || prev.expected_compensation,
        remarks: parsed.remarks || prev.remarks,
        cv_filename: parsed.cv_filename || file.name,
        cv_url: parsed.cv_url || '',
        current_stage: 'cv_received',
      }));
      setCvStatus({
        type: 'success',
        message: `Details auto-filled from "${file.name}". Please verify and click Add Candidate.`,
      });
    } catch (err: any) {
      setCvStatus({
        type: 'error',
        message: err?.response?.data?.detail || 'Could not parse CV file. You can still enter details manually.',
      });
    } finally {
      setCvParsing(false);
      e.target.value = '';
    }
  };

  const handleCreateCandidate = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await api.createCandidate(newCandidate as any);
      setShowCandidateModal(false);
      setCvStatus(null);
      setNewCandidate({
        full_name: '',
        email: '',
        phone: '',
        position: 'Senior Analyst',
        source_type: 'agency',
        current_stage: 'cv_received',
        expected_compensation: '',
        remarks: '',
        cv_filename: '',
        cv_url: '',
      });
      await fetchData();
    } catch (err) {
      console.error(err);
    }
  };

  const handleCreateRef = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await api.createReference({ ...newRef, date_of_contact: new Date().toISOString().split('T')[0] } as any);
      setShowRefModal(false);
      setNewRef({ contact_person: '', company_background: '', potential_candidate_name: '', role_fit: 'Senior Analyst', outcome: '', followup_date: '' });
      await fetchData();
    } catch (err) {
      console.error(err);
    }
  };

  const handleCreateConf = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await api.createConference(newConf as any);
      setShowConfModal(false);
      setNewConf({ name: '', event_date: '', location: '', attendance_status: 'planned', people_met: '', relevance_notes: '' });
      await fetchData();
    } catch (err) {
      console.error(err);
    }
  };

  const isAdminOrMgmt = currentUser?.role === 'admin' || currentUser?.role === 'management';

  const handleStageChange = async (candidate: Candidate, nextStage: string) => {
    if (!nextStage || nextStage === candidate.current_stage) return;

    // 1. Moving CV Received -> Screening MUST prompt for Salary Expectations
    if (nextStage === 'screening') {
      setSalaryModal({
        candidate,
        targetStage: 'screening',
        expected_compensation: candidate.expected_compensation || '',
      });
      return;
    }

    // 2. Moving Screening -> Interview requires Salary Expectations to already be entered
    if (nextStage === 'interview_scheduled' && !(candidate.expected_compensation || '').trim()) {
      setSalaryModal({
        candidate,
        targetStage: 'interview_scheduled',
        expected_compensation: '',
      });
      return;
    }

    try {
      await api.updateCandidate(candidate.id, { current_stage: nextStage as any });
      await fetchData();
    } catch (err: any) {
      alert(err?.response?.data?.detail || 'Could not update candidate stage.');
    }
  };

  const handleSalaryModalSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!salaryModal || !salaryModal.expected_compensation.trim()) return;
    try {
      setWorkflowSubmitting(true);
      await api.updateCandidate(salaryModal.candidate.id, {
        expected_compensation: salaryModal.expected_compensation.trim(),
        current_stage: salaryModal.targetStage as any,
      });
      setSalaryModal(null);
      await fetchData();
    } catch (err: any) {
      alert(err?.response?.data?.detail || 'Failed to update salary expectation.');
    } finally {
      setWorkflowSubmitting(false);
    }
  };

  const handleScheduleInterviewSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!interviewModal || !interviewModal.interview_date) return;
    try {
      setWorkflowSubmitting(true);
      await api.addCandidateInterview(interviewModal.candidate.id, {
        interview_date: interviewModal.interview_date,
        interview_time: interviewModal.interview_time,
        panel: interviewModal.panel.trim() || 'Management / Admin Panel',
        feedback: interviewModal.feedback.trim() || undefined,
        status: 'scheduled',
      });
      setInterviewModal(null);
      await fetchData();
    } catch (err: any) {
      alert(err?.response?.data?.detail || 'Failed to schedule interview.');
    } finally {
      setWorkflowSubmitting(false);
    }
  };

  const handleDecisionSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!decisionModal) return;
    try {
      setWorkflowSubmitting(true);
      await api.decideCandidateInterview(
        decisionModal.candidate.id,
        decisionModal.decision,
        decisionModal.feedback.trim() || undefined
      );
      setDecisionModal(null);
      await fetchData();
    } catch (err: any) {
      alert(err?.response?.data?.detail || 'Failed to record interview decision.');
    } finally {
      setWorkflowSubmitting(false);
    }
  };

  // Pipeline stages
  const stages = [
    { key: 'source', label: '1. Sourced' },
    { key: 'cv_received', label: '2. CV Received' },
    { key: 'screening', label: '3. Screening' },
    { key: 'interview_scheduled', label: '4. Interview' },
    { key: 'selected', label: '5. Selected' },
    { key: 'offer_released', label: '6. Offer' },
    { key: 'joined', label: '7. Joined' },
  ];

  const isInInterviewStage = (stage: string) =>
    stage === 'interview_scheduled' || stage === 'interview_completed' || stage === 'on_hold';

  const getScheduledInterview = (cand: Candidate) =>
    (cand.interviews || []).find((iv) => Boolean(iv.interview_date));

  const pendingInterviewCandidates = candidates.filter(
    (c) => (c.current_stage === 'interview_scheduled' || c.current_stage === 'interview_completed') && !getScheduledInterview(c)
  );

  const filteredCandidates = candidates.filter((c) => {
    if (positionFilter !== 'all' && c.position !== positionFilter) return false;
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
            GOAL 01: Hiring & Talent Acquisition
          </h1>
          <p className="text-sm text-slate-500">
            Priority roles: Senior Analyst, Senior Business Development, CAT II Fund Manager
          </p>
        </div>
        <div className="flex items-center gap-2">
          {section === 'pipeline' && (
            <div className="flex items-center gap-2">
              <button
                onClick={openCandidateModal}
                className="inline-flex items-center gap-1.5 px-3 py-2 bg-teal-600 text-white rounded-lg text-xs font-semibold hover:bg-teal-700 transition shadow-xs"
              >
                <Upload size={14} /> Upload CV (Auto-Fill)
              </button>
              <button
                onClick={openCandidateModal}
                className="inline-flex items-center gap-1.5 px-3 py-2 bg-slate-900 text-white rounded-lg text-xs font-semibold hover:bg-slate-800 transition"
              >
                <Plus size={14} /> Add Candidate
              </button>
            </div>
          )}
          {section === 'agencies' && (
            <button
              onClick={() => setShowAgencyModal(true)}
              className="inline-flex items-center gap-1.5 px-3 py-2 bg-slate-900 text-white rounded-lg text-xs font-semibold hover:bg-slate-800 transition"
            >
              <Plus size={14} /> Appoint Agency
            </button>
          )}
          {section === 'references' && (
            <button
              onClick={() => setShowRefModal(true)}
              className="inline-flex items-center gap-1.5 px-3 py-2 bg-slate-900 text-white rounded-lg text-xs font-semibold hover:bg-slate-800 transition"
            >
              <Plus size={14} /> Log Reference Call
            </button>
          )}
          {section === 'conferences' && (
            <button
              onClick={() => setShowConfModal(true)}
              className="inline-flex items-center gap-1.5 px-3 py-2 bg-slate-900 text-white rounded-lg text-xs font-semibold hover:bg-slate-800 transition"
            >
              <Plus size={14} /> Add Conference
            </button>
          )}
        </div>
      </div>

      {/* KPI Cards for 3 Sourcing Channels + Pipeline */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <div className="bg-white p-4 rounded-xl border border-slate-200 shadow-xs">
          <div className="flex items-center justify-between text-slate-500 mb-1">
            <span className="text-xs font-medium uppercase">Active Agencies</span>
            <Building size={16} className="text-slate-600" />
          </div>
          <div className="flex items-baseline gap-2">
            <span className="text-2xl font-bold text-slate-900 tabular-nums">{summary?.active_agencies || 0}</span>
            <span className="text-xs text-slate-500">/ {summary?.total_agencies || 0} total</span>
          </div>
          <span className="text-[11px] text-teal-600 font-medium mt-1 block">
            {summary?.total_cvs_received || 0} CVs received to date
          </span>
        </div>

        <div className="bg-white p-4 rounded-xl border border-slate-200 shadow-xs">
          <div className="flex items-center justify-between text-slate-500 mb-1">
            <span className="text-xs font-medium uppercase">Ref Calls (Wk)</span>
            <PhoneCall size={16} className="text-teal-600" />
          </div>
          <div className="flex items-baseline gap-2">
            <span className="text-2xl font-bold text-slate-900 tabular-nums">{summary?.reference_calls_this_week || 0}</span>
            <span className="text-xs text-slate-500">/ Target: {summary?.reference_calls_target || 4}</span>
          </div>
          <span className={`text-[11px] font-medium mt-1 block ${
            (summary?.reference_calls_this_week || 0) >= 4 ? 'text-emerald-600' : 'text-amber-600'
          }`}>
            {(summary?.reference_calls_this_week || 0) >= 4 ? 'Target Met This Week' : 'Below 4 calls target'}
          </span>
        </div>

        <div className="bg-white p-4 rounded-xl border border-slate-200 shadow-xs">
          <div className="flex items-center justify-between text-slate-500 mb-1">
            <span className="text-xs font-medium uppercase">Conferences (Mo)</span>
            <Calendar size={16} className="text-purple-600" />
          </div>
          <div className="flex items-baseline gap-2">
            <span className="text-2xl font-bold text-slate-900 tabular-nums">{summary?.conferences_this_month || 0}</span>
            <span className="text-xs text-slate-500">/ Target: 2</span>
          </div>
          <span className="text-[11px] text-slate-500 mt-1 block">Cadence: 1 every 15 days</span>
        </div>

        <div className="bg-white p-4 rounded-xl border border-slate-200 shadow-xs">
          <div className="flex items-center justify-between text-slate-500 mb-1">
            <span className="text-xs font-medium uppercase">Total Candidates</span>
            <Users size={16} className="text-sky-600" />
          </div>
          <div className="flex items-baseline gap-2">
            <span className="text-2xl font-bold text-slate-900 tabular-nums">{summary?.total_candidates || 0}</span>
            <span className="text-xs text-emerald-600 font-medium">Active Funnel</span>
          </div>
          <span className="text-[11px] text-slate-400 mt-1 block">3 Priority Profiles</span>
        </div>
      </div>

      {/* Navigation Controls: Tabs & Position Filter */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 bg-white p-3 rounded-xl border border-slate-200 shadow-xs">
        <div className="flex items-center gap-2 overflow-x-auto text-xs font-medium">
          <button
            onClick={() => setSection('pipeline')}
            className={`px-3 py-1.5 rounded-lg transition ${
              section === 'pipeline' ? 'bg-slate-900 text-white font-semibold' : 'text-slate-600 hover:bg-slate-100'
            }`}
          >
            Candidate Pipeline Funnel
          </button>
          <button
            onClick={() => setSection('agencies')}
            className={`px-3 py-1.5 rounded-lg transition ${
              section === 'agencies' ? 'bg-slate-900 text-white font-semibold' : 'text-slate-600 hover:bg-slate-100'
            }`}
          >
            A. Hiring Agency CRM ({agencies.length})
          </button>
          <button
            onClick={() => setSection('references')}
            className={`px-3 py-1.5 rounded-lg transition ${
              section === 'references' ? 'bg-slate-900 text-white font-semibold' : 'text-slate-600 hover:bg-slate-100'
            }`}
          >
            B. Professional Network (4/wk)
          </button>
          <button
            onClick={() => setSection('conferences')}
            className={`px-3 py-1.5 rounded-lg transition ${
              section === 'conferences' ? 'bg-slate-900 text-white font-semibold' : 'text-slate-600 hover:bg-slate-100'
            }`}
          >
            C. Conference Tracker (1/15 days)
          </button>
        </div>

        <div className="flex items-center gap-2 text-xs">
          <span className="text-slate-400">Position:</span>
          <select
            value={positionFilter}
            onChange={(e) => setPositionFilter(e.target.value)}
            className="px-2.5 py-1.5 bg-slate-50 border border-slate-200 rounded-lg text-slate-700 font-medium"
          >
            <option value="all">All 3 Positions</option>
            <option value="Senior Analyst">Senior Analyst</option>
            <option value="Senior BD">Senior BD</option>
            <option value="CAT II Fund Manager">CAT II Fund Manager</option>
          </select>
        </div>
      </div>

      {/* SECTION 1: CANDIDATE PIPELINE FUNNEL */}
      {section === 'pipeline' && (
        <div className="space-y-4">
          {/* Urgent Alert for Unscheduled Interviews */}
          {pendingInterviewCandidates.length > 0 && (
            <div className="bg-rose-50 border border-rose-200 rounded-xl p-4 shadow-xs flex flex-col md:flex-row md:items-center justify-between gap-3">
              <div className="flex items-start gap-3">
                <BellRing className="w-5 h-5 text-rose-600 shrink-0 mt-0.5 animate-pulse" />
                <div>
                  <h3 className="text-xs font-bold text-rose-900 uppercase tracking-wider">
                    Urgent Pending Task: {pendingInterviewCandidates.length} Interview Scheduling Alert
                    {pendingInterviewCandidates.length > 1 ? 's' : ''}
                  </h3>
                  <p className="text-xs text-rose-700 mt-0.5">
                    Following candidate(s) moved from Screening to Interview — please schedule Interview Date &amp; Time as soon as possible:
                  </p>
                  <div className="flex flex-wrap gap-2 mt-2">
                    {pendingInterviewCandidates.map((cand) => (
                      <button
                        key={cand.id}
                        type="button"
                        onClick={() =>
                          setInterviewModal({
                            candidate: cand,
                            interview_date: new Date().toISOString().split('T')[0],
                            interview_time: '11:00',
                            panel: 'Management / Admin Panel',
                            feedback: '',
                          })
                        }
                        className="inline-flex items-center gap-1.5 px-2.5 py-1 bg-white hover:bg-rose-100 text-rose-800 border border-rose-300 rounded-lg text-[11px] font-bold transition"
                      >
                        <Calendar size={11} />
                        Schedule: {cand.full_name} ({cand.position})
                      </button>
                    ))}
                  </div>
                </div>
              </div>
            </div>
          )}

          <div className="grid grid-cols-1 md:grid-cols-7 gap-3 overflow-x-auto pb-4">
            {stages.map((st) => {
              const stageCandidates = filteredCandidates.filter((c) =>
                st.key === 'interview_scheduled' ? isInInterviewStage(c.current_stage) : c.current_stage === st.key
              );
              return (
                <div key={st.key} className="bg-slate-50 rounded-xl p-3 border border-slate-200/80 min-w-[165px] flex flex-col justify-between">
                  <div>
                    <div className="flex items-center justify-between mb-2">
                      <span className="text-[11px] font-bold text-slate-700 uppercase tracking-wider">{st.label}</span>
                      <span className="w-5 h-5 rounded-full bg-white border border-slate-200 text-slate-700 font-bold text-[10px] flex items-center justify-center">
                        {stageCandidates.length}
                      </span>
                    </div>

                    <div className="space-y-2 mt-2">
                      {stageCandidates.map((cand) => {
                        const scheduledIv = getScheduledInterview(cand);
                        const needsScheduling =
                          (cand.current_stage === 'interview_scheduled' || cand.current_stage === 'interview_completed') &&
                          !scheduledIv;

                        return (
                          <div
                            key={cand.id}
                            className={`p-2.5 bg-white rounded-lg border shadow-xs transition text-xs space-y-1.5 ${
                              needsScheduling
                                ? 'border-rose-300 ring-1 ring-rose-200'
                                : cand.current_stage === 'on_hold'
                                ? 'border-amber-300'
                                : 'border-slate-200 hover:border-teal-500'
                            }`}
                          >
                            <div className="flex items-start justify-between gap-1">
                              <p className="font-bold text-slate-900 leading-tight">{cand.full_name}</p>
                              {cand.current_stage === 'on_hold' && (
                                <span className="px-1.5 py-0.5 rounded bg-amber-100 text-amber-800 text-[9px] font-extrabold uppercase shrink-0">
                                  Hold
                                </span>
                              )}
                            </div>

                            <span className="inline-block px-1.5 py-0.5 rounded text-[10px] bg-slate-100 text-slate-600 font-medium">
                              {cand.position}
                            </span>

                            <span className="block text-[10px] text-slate-400 capitalize">
                              Source: {cand.source_type}
                            </span>

                            {cand.expected_compensation && (
                              <div className="text-[10px] font-semibold text-slate-700 bg-slate-50 px-1.5 py-0.5 rounded border border-slate-100 inline-flex items-center gap-1">
                                <IndianRupee size={9} className="text-teal-600" />
                                CTC: {cand.expected_compensation}
                              </div>
                            )}

                            {cand.cv_url && (
                              <a
                                href={cand.cv_url}
                                target="_blank"
                                rel="noopener noreferrer"
                                className="inline-flex items-center gap-1 text-[10px] font-semibold text-teal-600 hover:text-teal-700 hover:underline pt-0.5"
                              >
                                <FileText size={10} /> View CV <ExternalLink size={9} />
                              </a>
                            )}

                            {/* Scheduled Interview Display */}
                            {isInInterviewStage(cand.current_stage) && scheduledIv && (
                              <div className="p-1.5 bg-teal-50/70 border border-teal-200 rounded text-[10px] text-teal-900 space-y-0.5">
                                <div className="font-bold flex items-center gap-1">
                                  <Calendar size={10} />
                                  {scheduledIv.interview_date}
                                  {scheduledIv.interview_time ? ` • ${scheduledIv.interview_time}` : ''}
                                </div>
                                {scheduledIv.panel && (
                                  <div className="text-[9px] text-teal-700 truncate">Panel: {scheduledIv.panel}</div>
                                )}
                              </div>
                            )}

                            {/* Urgent Alert if Interview NOT scheduled yet */}
                            {needsScheduling && (
                              <div className="p-1.5 bg-rose-50 border border-rose-200 rounded text-[10px] text-rose-800 font-semibold flex items-center gap-1">
                                <AlertTriangle size={10} className="text-rose-600 shrink-0" />
                                Schedule Date &amp; Time!
                              </div>
                            )}

                            {/* Step-by-step stage actions */}
                            <div className="pt-2 border-t border-slate-100 space-y-1.5">
                              {cand.current_stage === 'source' && (
                                <button
                                  type="button"
                                  onClick={() => handleStageChange(cand, 'cv_received')}
                                  className="w-full py-1 px-2 bg-slate-900 hover:bg-slate-800 text-white rounded text-[10px] font-semibold flex items-center justify-center gap-1 transition"
                                >
                                  Move to 2. CV Received <ArrowRight size={10} />
                                </button>
                              )}

                              {cand.current_stage === 'cv_received' && (
                                <button
                                  type="button"
                                  onClick={() => handleStageChange(cand, 'screening')}
                                  className="w-full py-1 px-2 bg-slate-900 hover:bg-slate-800 text-white rounded text-[10px] font-semibold flex items-center justify-center gap-1 transition"
                                >
                                  Move to 3. Screening <ArrowRight size={10} />
                                </button>
                              )}

                              {cand.current_stage === 'screening' && (
                                <button
                                  type="button"
                                  onClick={() => handleStageChange(cand, 'interview_scheduled')}
                                  className="w-full py-1 px-2 bg-teal-600 hover:bg-teal-700 text-white rounded text-[10px] font-semibold flex items-center justify-center gap-1 transition"
                                >
                                  Move to 4. Interview <ArrowRight size={10} />
                                </button>
                              )}

                              {isInInterviewStage(cand.current_stage) && (
                                <div className="space-y-1.5">
                                  <button
                                    type="button"
                                    onClick={() =>
                                      setInterviewModal({
                                        candidate: cand,
                                        interview_date: scheduledIv?.interview_date || new Date().toISOString().split('T')[0],
                                        interview_time: scheduledIv?.interview_time || '11:00',
                                        panel: scheduledIv?.panel || 'Management / Admin Panel',
                                        feedback: scheduledIv?.feedback || '',
                                      })
                                    }
                                    className={`w-full py-1 px-2 rounded text-[10px] font-bold flex items-center justify-center gap-1 transition ${
                                      needsScheduling
                                        ? 'bg-rose-600 hover:bg-rose-700 text-white'
                                        : 'bg-slate-100 hover:bg-slate-200 text-slate-700'
                                    }`}
                                  >
                                    <Calendar size={10} />
                                    {scheduledIv ? 'Reschedule Interview' : 'Schedule Date & Time'}
                                  </button>

                                  {scheduledIv && (
                                    isAdminOrMgmt ? (
                                      <div className="grid grid-cols-3 gap-1">
                                        <button
                                          type="button"
                                          onClick={() =>
                                            setDecisionModal({ candidate: cand, decision: 'selected', feedback: '' })
                                          }
                                          className="py-1 bg-emerald-600 hover:bg-emerald-700 text-white rounded text-[10px] font-bold transition"
                                        >
                                          Final
                                        </button>
                                        <button
                                          type="button"
                                          onClick={() =>
                                            setDecisionModal({ candidate: cand, decision: 'on_hold', feedback: '' })
                                          }
                                          className="py-1 bg-amber-500 hover:bg-amber-600 text-white rounded text-[10px] font-bold transition"
                                        >
                                          Hold
                                        </button>
                                        <button
                                          type="button"
                                          onClick={() =>
                                            setDecisionModal({ candidate: cand, decision: 'rejected', feedback: '' })
                                          }
                                          className="py-1 bg-rose-600 hover:bg-rose-700 text-white rounded text-[10px] font-bold transition"
                                        >
                                          Reject
                                        </button>
                                      </div>
                                    ) : (
                                      <div className="text-[10px] text-center py-1 px-1.5 bg-slate-100 text-slate-600 rounded font-semibold flex items-center justify-center gap-1">
                                        <ShieldCheck size={10} className="text-teal-600" />
                                        Awaiting Mgmt / Admin Approval
                                      </div>
                                    )
                                  )}
                                </div>
                              )}

                              {cand.current_stage === 'selected' && (
                                isAdminOrMgmt ? (
                                  <button
                                    type="button"
                                    onClick={() => handleStageChange(cand, 'offer_released')}
                                    className="w-full py-1 px-2 bg-emerald-600 hover:bg-emerald-700 text-white rounded text-[10px] font-semibold flex items-center justify-center gap-1 transition"
                                  >
                                    Move to 6. Offer <ArrowRight size={10} />
                                  </button>
                                ) : (
                                  <div className="text-[10px] text-center py-1 bg-slate-100 text-slate-500 rounded font-medium">
                                    Admin / Mgmt Approval Required
                                  </div>
                                )
                              )}

                              {cand.current_stage === 'offer_released' && (
                                isAdminOrMgmt ? (
                                  <button
                                    type="button"
                                    onClick={() => handleStageChange(cand, 'joined')}
                                    className="w-full py-1 px-2 bg-teal-600 hover:bg-teal-700 text-white rounded text-[10px] font-semibold flex items-center justify-center gap-1 transition"
                                  >
                                    Move to 7. Joined <ArrowRight size={10} />
                                  </button>
                                ) : (
                                  <div className="text-[10px] text-center py-1 bg-slate-100 text-slate-500 rounded font-medium">
                                    Admin / Mgmt Approval Required
                                  </div>
                                )
                              )}

                              {cand.current_stage === 'joined' && (
                                <div className="text-[10px] text-center py-1 bg-emerald-50 text-emerald-700 border border-emerald-200 rounded font-bold flex items-center justify-center gap-1">
                                  <CheckCircle2 size={10} /> Joined
                                </div>
                              )}
                            </div>
                          </div>
                        );
                      })}
                    </div>
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      )}

      {/* SECTION 2: HIRING AGENCY CRM */}
      {section === 'agencies' && (
        <div className="bg-white rounded-xl border border-slate-200 overflow-hidden shadow-xs">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-50 border-b border-slate-200 text-slate-500 font-semibold uppercase tracking-wider">
              <tr>
                <th className="py-3 px-4">Agency Name</th>
                <th className="py-3 px-4">Position Assigned</th>
                <th className="py-3 px-4">Contact Person</th>
                <th className="py-3 px-4">CV Target</th>
                <th className="py-3 px-4">Total CVs</th>
                <th className="py-3 px-4">Last CV Date</th>
                <th className="py-3 px-4">Next Follow-up</th>
                <th className="py-3 px-4">Status</th>
                <th className="py-3 px-4">Remarks / Reason if No CV</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {agencies.map((ag) => (
                <tr key={ag.id} className="hover:bg-slate-50 transition">
                  <td className="py-3 px-4 font-bold text-slate-900">{ag.name}</td>
                  <td className="py-3 px-4">
                    <span className="px-2 py-0.5 rounded bg-slate-100 text-slate-700 font-medium">
                      {ag.position_assigned}
                    </span>
                  </td>
                  <td className="py-3 px-4 text-slate-600">
                    <div>{ag.contact_person || '—'}</div>
                    <div className="text-[10px] text-slate-400">{ag.contact_email}</div>
                  </td>
                  <td className="py-3 px-4 tabular-nums font-semibold">{ag.target_cvs || 10}</td>
                  <td className="py-3 px-4 tabular-nums font-bold text-emerald-600">{ag.total_cvs_received}</td>
                  <td className="py-3 px-4 tabular-nums text-slate-500">{ag.last_cv_received_date || '—'}</td>
                  <td className="py-3 px-4 tabular-nums font-medium text-slate-700">{ag.next_followup_date || '—'}</td>
                  <td className="py-3 px-4">
                    <span className={`px-2 py-0.5 rounded text-[10px] font-bold uppercase ${
                      ag.status === 'active'
                        ? 'bg-emerald-50 text-emerald-700 border border-emerald-200'
                        : 'bg-rose-50 text-rose-700 border border-rose-200'
                    }`}>
                      {ag.status}
                    </span>
                  </td>
                  <td className="py-3 px-4 text-slate-500 max-w-xs truncate">
                    {ag.reason_for_no_cv || ag.remarks || '—'}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {/* SECTION 3: PROFESSIONAL REFERENCES (Target: 4 calls per week) */}
      {section === 'references' && (
        <div className="bg-white rounded-xl border border-slate-200 overflow-hidden shadow-xs">
          <div className="p-4 bg-teal-50/50 border-b border-teal-100 flex items-center justify-between text-xs">
            <span className="font-semibold text-teal-900 flex items-center gap-1.5">
              <PhoneCall size={14} className="text-teal-600" />
              Professional Reference Calls — Proposed Target: 4 calls per week
            </span>
            <span className="font-bold text-teal-700 tabular-nums">
              {references.length} calls logged
            </span>
          </div>
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-50 border-b border-slate-200 text-slate-500 font-semibold uppercase tracking-wider">
              <tr>
                <th className="py-3 px-4">Contact Person</th>
                <th className="py-3 px-4">Company / Professional Background</th>
                <th className="py-3 px-4">Potential Candidate</th>
                <th className="py-3 px-4">Role Fit</th>
                <th className="py-3 px-4">Contact Date</th>
                <th className="py-3 px-4">Outcome / Next Action</th>
                <th className="py-3 px-4">Follow-up Date</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {references.length === 0 ? (
                <tr>
                  <td colSpan={7} className="py-8 text-center text-slate-400">No reference calls logged yet.</td>
                </tr>
              ) : (
                references.map((ref) => (
                  <tr key={ref.id} className="hover:bg-slate-50 transition">
                    <td className="py-3 px-4 font-bold text-slate-900">{ref.contact_person}</td>
                    <td className="py-3 px-4 text-slate-600">{ref.company_background || '—'}</td>
                    <td className="py-3 px-4 font-medium text-slate-800">{ref.potential_candidate_name || '—'}</td>
                    <td className="py-3 px-4">
                      <span className="px-2 py-0.5 rounded bg-slate-100 text-slate-700 font-medium">
                        {ref.role_fit || 'Senior Analyst'}
                      </span>
                    </td>
                    <td className="py-3 px-4 tabular-nums text-slate-500">{ref.date_of_contact || '—'}</td>
                    <td className="py-3 px-4 text-slate-700 max-w-xs">{ref.outcome || '—'}</td>
                    <td className="py-3 px-4 tabular-nums font-semibold text-slate-700">{ref.followup_date || '—'}</td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      )}

      {/* SECTION 4: CONFERENCE TRACKER (Target: 1 every 15 days) */}
      {section === 'conferences' && (
        <div className="bg-white rounded-xl border border-slate-200 overflow-hidden shadow-xs">
          <div className="p-4 bg-purple-50/50 border-b border-purple-100 flex items-center justify-between text-xs">
            <span className="font-semibold text-purple-900 flex items-center gap-1.5">
              <Calendar size={14} className="text-purple-600" />
              Industry Conference Tracker — Proposed Cadence: One event every 15 days
            </span>
            <span className="font-bold text-purple-700 tabular-nums">
              {conferences.length} events tracked
            </span>
          </div>
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-50 border-b border-slate-200 text-slate-500 font-semibold uppercase tracking-wider">
              <tr>
                <th className="py-3 px-4">Event Name</th>
                <th className="py-3 px-4">Conference Date</th>
                <th className="py-3 px-4">Location</th>
                <th className="py-3 px-4">Attendance Status</th>
                <th className="py-3 px-4">People Met / Network Contacts</th>
                <th className="py-3 px-4">Post-Event Follow-up</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {conferences.length === 0 ? (
                <tr>
                  <td colSpan={6} className="py-8 text-center text-slate-400">No industry events logged yet.</td>
                </tr>
              ) : (
                conferences.map((conf) => (
                  <tr key={conf.id} className="hover:bg-slate-50 transition">
                    <td className="py-3 px-4 font-bold text-slate-900">{conf.name}</td>
                    <td className="py-3 px-4 tabular-nums text-slate-600">{conf.event_date || '—'}</td>
                    <td className="py-3 px-4 text-slate-600">{conf.location || '—'}</td>
                    <td className="py-3 px-4">
                      <span className={`px-2 py-0.5 rounded text-[10px] font-bold uppercase ${
                        conf.attendance_status === 'attended'
                          ? 'bg-emerald-50 text-emerald-700 border border-emerald-200'
                          : conf.attendance_status === 'registered'
                          ? 'bg-sky-50 text-sky-700 border border-sky-200'
                          : 'bg-slate-100 text-slate-700'
                      }`}>
                        {conf.attendance_status}
                      </span>
                    </td>
                    <td className="py-3 px-4 text-slate-700 max-w-xs">{conf.people_met || '—'}</td>
                    <td className="py-3 px-4 text-slate-700 max-w-xs">{conf.post_event_followups || '—'}</td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      )}

      {/* Candidate Modal */}
      {showCandidateModal && (
        <div className="fixed inset-0 z-50 bg-slate-900/40 backdrop-blur-xs flex items-center justify-center p-4">
          <div className="bg-white rounded-xl max-w-lg w-full p-6 shadow-2xl border border-slate-200 animate-in fade-in zoom-in-95 max-h-[90vh] overflow-y-auto">
            <div className="flex items-center justify-between mb-4">
              <div>
                <h2 className="text-base font-bold text-slate-900">Add Candidate / Upload CV</h2>
                <p className="text-[11px] text-slate-500">Select Target Position &amp; Source Type, then upload CV PDF to auto-fill details.</p>
              </div>
              <button
                type="button"
                onClick={() => setShowCandidateModal(false)}
                className="text-slate-400 hover:text-slate-600 text-lg font-bold"
              >
                &times;
              </button>
            </div>
            <form onSubmit={handleCreateCandidate} className="space-y-3 text-xs">
              {/* Step 1: Required Position & Source Type */}
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="font-semibold text-slate-700 block mb-1">Target Position *</label>
                  <select
                    value={newCandidate.position}
                    onChange={(e) => setNewCandidate({ ...newCandidate, position: e.target.value })}
                    className="w-full px-3 py-2 border rounded-lg bg-white"
                  >
                    <option value="Senior Analyst">Senior Analyst</option>
                    <option value="Senior BD">Senior BD</option>
                    <option value="CAT II Fund Manager">CAT II Fund Manager</option>
                  </select>
                </div>
                <div>
                  <label className="font-semibold text-slate-700 block mb-1">Source Type *</label>
                  <select
                    value={newCandidate.source_type}
                    onChange={(e) => setNewCandidate({ ...newCandidate, source_type: e.target.value })}
                    className="w-full px-3 py-2 border rounded-lg bg-white"
                  >
                    <option value="agency">Agency</option>
                    <option value="network">Professional Network</option>
                    <option value="conference">Conference Lead</option>
                    <option value="referral">Referral</option>
                    <option value="direct">Direct Sourcing</option>
                  </select>
                </div>
              </div>

              {/* Step 2: CV Upload Auto-Extract Box */}
              <div className="p-3.5 rounded-xl border-2 border-dashed border-teal-300 bg-teal-50/50">
                <div className="flex items-center justify-between gap-3">
                  <div className="flex items-start gap-2.5">
                    <Sparkles className="w-4 h-4 text-teal-600 shrink-0 mt-0.5" />
                    <div>
                      <p className="font-bold text-slate-800">Upload CV (PDF / DOCX / TXT)</p>
                      <p className="text-[11px] text-slate-500">
                        Automatically extracts Name, Email, Phone, CTC &amp; Profile Summary
                      </p>
                    </div>
                  </div>
                  <label className={`px-3 py-1.5 rounded-lg font-semibold text-white cursor-pointer shrink-0 transition ${
                    cvParsing ? 'bg-slate-400 cursor-wait' : 'bg-teal-600 hover:bg-teal-700'
                  }`}>
                    {cvParsing ? 'Reading CV...' : newCandidate.cv_filename ? 'Replace CV' : 'Choose CV'}
                    <input
                      type="file"
                      accept=".pdf,.docx,.txt"
                      disabled={cvParsing}
                      onChange={handleCvFileUpload}
                      className="hidden"
                    />
                  </label>
                </div>

                {cvStatus && (
                  <div className={`mt-2.5 p-2 rounded-lg text-[11px] font-medium flex items-center gap-1.5 ${
                    cvStatus.type === 'success'
                      ? 'bg-emerald-100/80 text-emerald-800 border border-emerald-200'
                      : 'bg-rose-100/80 text-rose-800 border border-rose-200'
                  }`}>
                    {cvStatus.type === 'success' ? <CheckCircle2 size={13} /> : <AlertTriangle size={13} />}
                    <span>{cvStatus.message}</span>
                  </div>
                )}
              </div>

              {/* Step 3: Auto-filled / Editable Candidate Details */}
              <div>
                <label className="font-semibold text-slate-700 block mb-1">Full Name *</label>
                <input
                  type="text"
                  required
                  placeholder="Auto-filled from CV or enter manually"
                  value={newCandidate.full_name}
                  onChange={(e) => setNewCandidate({ ...newCandidate, full_name: e.target.value })}
                  className="w-full px-3 py-2 border rounded-lg"
                />
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="font-semibold text-slate-700 block mb-1">Email</label>
                  <input
                    type="email"
                    placeholder="email@example.com"
                    value={newCandidate.email}
                    onChange={(e) => setNewCandidate({ ...newCandidate, email: e.target.value })}
                    className="w-full px-3 py-2 border rounded-lg"
                  />
                </div>
                <div>
                  <label className="font-semibold text-slate-700 block mb-1">Phone</label>
                  <input
                    type="text"
                    placeholder="+91..."
                    value={newCandidate.phone}
                    onChange={(e) => setNewCandidate({ ...newCandidate, phone: e.target.value })}
                    className="w-full px-3 py-2 border rounded-lg"
                  />
                </div>
              </div>
              <div>
                <label className="font-semibold text-slate-700 block mb-1">Expected Compensation</label>
                <input
                  type="text"
                  placeholder="e.g. 24 LPA"
                  value={newCandidate.expected_compensation}
                  onChange={(e) => setNewCandidate({ ...newCandidate, expected_compensation: e.target.value })}
                  className="w-full px-3 py-2 border rounded-lg"
                />
              </div>
              <div>
                <label className="font-semibold text-slate-700 block mb-1">Extracted Profile / Remarks</label>
                <textarea
                  rows={2}
                  placeholder="Experience, qualifications, LinkedIn, or notes..."
                  value={newCandidate.remarks}
                  onChange={(e) => setNewCandidate({ ...newCandidate, remarks: e.target.value })}
                  className="w-full px-3 py-2 border rounded-lg"
                />
              </div>
              <div className="flex justify-end gap-2 pt-3">
                <button
                  type="button"
                  onClick={() => setShowCandidateModal(false)}
                  className="px-3 py-1.5 border rounded-lg text-slate-600 hover:bg-slate-50"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={cvParsing}
                  className="px-4 py-1.5 bg-slate-900 text-white rounded-lg font-semibold hover:bg-slate-800 disabled:opacity-50"
                >
                  Add Candidate
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Agency Modal */}
      {showAgencyModal && (
        <div className="fixed inset-0 z-50 bg-slate-900/40 backdrop-blur-xs flex items-center justify-center p-4">
          <div className="bg-white rounded-xl max-w-md w-full p-6 shadow-2xl border border-slate-200 animate-in fade-in zoom-in-95">
            <h2 className="text-base font-bold text-slate-900 mb-4">Appoint Recruitment Agency</h2>
            <form onSubmit={handleCreateAgency} className="space-y-3 text-xs">
              <div>
                <label className="font-semibold text-slate-700 block mb-1">Agency Name *</label>
                <input
                  type="text"
                  required
                  placeholder="e.g. ExecSearch Global"
                  value={newAgency.name}
                  onChange={(e) => setNewAgency({ ...newAgency, name: e.target.value })}
                  className="w-full px-3 py-2 border rounded-lg"
                />
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="font-semibold text-slate-700 block mb-1">Position Assigned</label>
                  <select
                    value={newAgency.position_assigned}
                    onChange={(e) => setNewAgency({ ...newAgency, position_assigned: e.target.value as any })}
                    className="w-full px-3 py-2 border rounded-lg"
                  >
                    <option value="Senior Analyst">Senior Analyst</option>
                    <option value="Senior BD">Senior BD</option>
                    <option value="CAT II Fund Manager">CAT II Fund Manager</option>
                  </select>
                </div>
                <div>
                  <label className="font-semibold text-slate-700 block mb-1">Target CV Count</label>
                  <input
                    type="number"
                    value={newAgency.target_cvs}
                    onChange={(e) => setNewAgency({ ...newAgency, target_cvs: parseInt(e.target.value) || 10 })}
                    className="w-full px-3 py-2 border rounded-lg"
                  />
                </div>
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="font-semibold text-slate-700 block mb-1">Contact Person</label>
                  <input
                    type="text"
                    value={newAgency.contact_person}
                    onChange={(e) => setNewAgency({ ...newAgency, contact_person: e.target.value })}
                    className="w-full px-3 py-2 border rounded-lg"
                  />
                </div>
                <div>
                  <label className="font-semibold text-slate-700 block mb-1">Contact Email</label>
                  <input
                    type="email"
                    value={newAgency.contact_email}
                    onChange={(e) => setNewAgency({ ...newAgency, contact_email: e.target.value })}
                    className="w-full px-3 py-2 border rounded-lg"
                  />
                </div>
              </div>
              <div className="flex justify-end gap-2 pt-3">
                <button
                  type="button"
                  onClick={() => setShowAgencyModal(false)}
                  className="px-3 py-1.5 border rounded-lg text-slate-600 hover:bg-slate-50"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="px-4 py-1.5 bg-slate-900 text-white rounded-lg font-semibold hover:bg-slate-800"
                >
                  Appoint Agency
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Reference Call Modal */}
      {showRefModal && (
        <div className="fixed inset-0 z-50 bg-slate-900/40 backdrop-blur-xs flex items-center justify-center p-4">
          <div className="bg-white rounded-xl max-w-md w-full p-6 shadow-2xl border border-slate-200 animate-in fade-in zoom-in-95">
            <h2 className="text-base font-bold text-slate-900 mb-4">Log Reference Call (Target: 4/week)</h2>
            <form onSubmit={handleCreateRef} className="space-y-3 text-xs">
              <div>
                <label className="font-semibold text-slate-700 block mb-1">Contact Person *</label>
                <input
                  type="text"
                  required
                  placeholder="Senior professional / industry peer"
                  value={newRef.contact_person}
                  onChange={(e) => setNewRef({ ...newRef, contact_person: e.target.value })}
                  className="w-full px-3 py-2 border rounded-lg"
                />
              </div>
              <div>
                <label className="font-semibold text-slate-700 block mb-1">Company / Background</label>
                <input
                  type="text"
                  placeholder="e.g. Partner at Matrix Capital"
                  value={newRef.company_background}
                  onChange={(e) => setNewRef({ ...newRef, company_background: e.target.value })}
                  className="w-full px-3 py-2 border rounded-lg"
                />
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="font-semibold text-slate-700 block mb-1">Potential Candidate Referred</label>
                  <input
                    type="text"
                    placeholder="Candidate name"
                    value={newRef.potential_candidate_name}
                    onChange={(e) => setNewRef({ ...newRef, potential_candidate_name: e.target.value })}
                    className="w-full px-3 py-2 border rounded-lg"
                  />
                </div>
                <div>
                  <label className="font-semibold text-slate-700 block mb-1">Role Fit</label>
                  <select
                    value={newRef.role_fit}
                    onChange={(e) => setNewRef({ ...newRef, role_fit: e.target.value })}
                    className="w-full px-3 py-2 border rounded-lg"
                  >
                    <option value="Senior Analyst">Senior Analyst</option>
                    <option value="Senior BD">Senior BD</option>
                    <option value="CAT II Fund Manager">CAT II Fund Manager</option>
                  </select>
                </div>
              </div>
              <div>
                <label className="font-semibold text-slate-700 block mb-1">Outcome / Discussion Notes</label>
                <textarea
                  rows={2}
                  value={newRef.outcome}
                  onChange={(e) => setNewRef({ ...newRef, outcome: e.target.value })}
                  className="w-full px-3 py-2 border rounded-lg"
                  placeholder="Details of call and candidate interest"
                />
              </div>
              <div className="flex justify-end gap-2 pt-3">
                <button
                  type="button"
                  onClick={() => setShowRefModal(false)}
                  className="px-3 py-1.5 border rounded-lg text-slate-600 hover:bg-slate-50"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="px-4 py-1.5 bg-slate-900 text-white rounded-lg font-semibold hover:bg-slate-800"
                >
                  Save Call Log
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Conference Modal */}
      {showConfModal && (
        <div className="fixed inset-0 z-50 bg-slate-900/40 backdrop-blur-xs flex items-center justify-center p-4">
          <div className="bg-white rounded-xl max-w-md w-full p-6 shadow-2xl border border-slate-200 animate-in fade-in zoom-in-95">
            <h2 className="text-base font-bold text-slate-900 mb-4">Track Conference / Event (1/15 days)</h2>
            <form onSubmit={handleCreateConf} className="space-y-3 text-xs">
              <div>
                <label className="font-semibold text-slate-700 block mb-1">Conference Name *</label>
                <input
                  type="text"
                  required
                  placeholder="e.g. IVCA Conclave 2026"
                  value={newConf.name}
                  onChange={(e) => setNewConf({ ...newConf, name: e.target.value })}
                  className="w-full px-3 py-2 border rounded-lg"
                />
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="font-semibold text-slate-700 block mb-1">Date</label>
                  <input
                    type="date"
                    value={newConf.event_date}
                    onChange={(e) => setNewConf({ ...newConf, event_date: e.target.value })}
                    className="w-full px-3 py-2 border rounded-lg"
                  />
                </div>
                <div>
                  <label className="font-semibold text-slate-700 block mb-1">Location</label>
                  <input
                    type="text"
                    placeholder="Mumbai / Bangalore"
                    value={newConf.location}
                    onChange={(e) => setNewConf({ ...newConf, location: e.target.value })}
                    className="w-full px-3 py-2 border rounded-lg"
                  />
                </div>
              </div>
              <div>
                <label className="font-semibold text-slate-700 block mb-1">Status</label>
                <select
                  value={newConf.attendance_status}
                  onChange={(e) => setNewConf({ ...newConf, attendance_status: e.target.value as any })}
                  className="w-full px-3 py-2 border rounded-lg"
                >
                  <option value="planned">Planned</option>
                  <option value="registered">Registered</option>
                  <option value="attended">Attended</option>
                  <option value="missed">Missed</option>
                </select>
              </div>
              <div>
                <label className="font-semibold text-slate-700 block mb-1">People Met / Contacts Identified</label>
                <textarea
                  rows={2}
                  value={newConf.people_met}
                  onChange={(e) => setNewConf({ ...newConf, people_met: e.target.value })}
                  className="w-full px-3 py-2 border rounded-lg"
                  placeholder="Names, firms and potential candidate leads"
                />
              </div>
              <div className="flex justify-end gap-2 pt-3">
                <button
                  type="button"
                  onClick={() => setShowConfModal(false)}
                  className="px-3 py-1.5 border rounded-lg text-slate-600 hover:bg-slate-50"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="px-4 py-1.5 bg-slate-900 text-white rounded-lg font-semibold hover:bg-slate-800"
                >
                  Save Conference
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Salary Expectations Modal (CV Received -> Screening / Screening -> Interview) */}
      {salaryModal && (
        <div className="fixed inset-0 z-50 bg-slate-900/50 backdrop-blur-xs flex items-center justify-center p-4">
          <div className="bg-white rounded-xl max-w-sm w-full p-6 shadow-2xl border border-slate-200 animate-in fade-in zoom-in-95">
            <h2 className="text-base font-bold text-slate-900 mb-1 flex items-center gap-2">
              <IndianRupee size={16} className="text-teal-600" />
              Salary Expectations Required
            </h2>
            <p className="text-xs text-slate-500 mb-4">
              Enter expected compensation for <strong>{salaryModal.candidate.full_name}</strong> ({salaryModal.candidate.position}) before proceeding to{' '}
              <strong>{salaryModal.targetStage === 'screening' ? '3. Screening' : '4. Interview'}</strong>.
            </p>
            <form onSubmit={handleSalaryModalSubmit} className="space-y-3 text-xs">
              <div>
                <label className="font-semibold text-slate-700 block mb-1">Expected Salary / CTC *</label>
                <input
                  type="text"
                  required
                  autoFocus
                  placeholder="e.g. 24 LPA or 18-22 LPA"
                  value={salaryModal.expected_compensation}
                  onChange={(e) =>
                    setSalaryModal({ ...salaryModal, expected_compensation: e.target.value })
                  }
                  className="w-full px-3 py-2 border rounded-lg"
                />
              </div>
              <div className="flex justify-end gap-2 pt-3 border-t border-slate-100">
                <button
                  type="button"
                  onClick={() => setSalaryModal(null)}
                  className="px-3 py-1.5 border rounded-lg text-slate-600 hover:bg-slate-50"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={workflowSubmitting || !salaryModal.expected_compensation.trim()}
                  className="px-4 py-1.5 bg-slate-900 text-white rounded-lg font-semibold hover:bg-slate-800 disabled:opacity-50"
                >
                  {workflowSubmitting ? 'Saving...' : 'Save & Proceed'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Schedule Interview Date & Time Modal */}
      {interviewModal && (
        <div className="fixed inset-0 z-50 bg-slate-900/50 backdrop-blur-xs flex items-center justify-center p-4">
          <div className="bg-white rounded-xl max-w-md w-full p-6 shadow-2xl border border-slate-200 animate-in fade-in zoom-in-95">
            <h2 className="text-base font-bold text-slate-900 mb-1 flex items-center gap-2">
              <Calendar size={16} className="text-teal-600" />
              Schedule Candidate Interview
            </h2>
            <p className="text-xs text-slate-500 mb-4">
              Set Interview Date &amp; Time for <strong>{interviewModal.candidate.full_name}</strong> ({interviewModal.candidate.position}).
            </p>
            <form onSubmit={handleScheduleInterviewSubmit} className="space-y-3 text-xs">
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="font-semibold text-slate-700 block mb-1">Interview Date *</label>
                  <input
                    type="date"
                    required
                    value={interviewModal.interview_date}
                    onChange={(e) =>
                      setInterviewModal({ ...interviewModal, interview_date: e.target.value })
                    }
                    className="w-full px-3 py-2 border rounded-lg"
                  />
                </div>
                <div>
                  <label className="font-semibold text-slate-700 block mb-1">Interview Time *</label>
                  <input
                    type="time"
                    required
                    value={interviewModal.interview_time}
                    onChange={(e) =>
                      setInterviewModal({ ...interviewModal, interview_time: e.target.value })
                    }
                    className="w-full px-3 py-2 border rounded-lg"
                  />
                </div>
              </div>
              <div>
                <label className="font-semibold text-slate-700 block mb-1">Interview Panel</label>
                <input
                  type="text"
                  placeholder="e.g. Mr. Abhishek, Ms. Vedahai"
                  value={interviewModal.panel}
                  onChange={(e) => setInterviewModal({ ...interviewModal, panel: e.target.value })}
                  className="w-full px-3 py-2 border rounded-lg"
                />
              </div>
              <div>
                <label className="font-semibold text-slate-700 block mb-1">Interview Notes / Round Info</label>
                <textarea
                  rows={2}
                  placeholder="Meeting link, round details, or focus areas..."
                  value={interviewModal.feedback}
                  onChange={(e) =>
                    setInterviewModal({ ...interviewModal, feedback: e.target.value })
                  }
                  className="w-full px-3 py-2 border rounded-lg"
                />
              </div>
              <div className="flex justify-end gap-2 pt-3 border-t border-slate-100">
                <button
                  type="button"
                  onClick={() => setInterviewModal(null)}
                  className="px-3 py-1.5 border rounded-lg text-slate-600 hover:bg-slate-50"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={workflowSubmitting}
                  className="px-4 py-1.5 bg-teal-600 text-white rounded-lg font-semibold hover:bg-teal-700 disabled:opacity-50"
                >
                  {workflowSubmitting ? 'Scheduling...' : 'Confirm Schedule'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Admin / Management Final / Hold / Reject Modal */}
      {decisionModal && (
        <div className="fixed inset-0 z-50 bg-slate-900/50 backdrop-blur-xs flex items-center justify-center p-4">
          <div className="bg-white rounded-xl max-w-sm w-full p-6 shadow-2xl border border-slate-200 animate-in fade-in zoom-in-95">
            <h2 className="text-base font-bold text-slate-900 mb-1 flex items-center gap-2">
              <ShieldCheck size={16} className="text-teal-600" />
              Confirm Interview Decision:{' '}
              <span className="uppercase">
                {decisionModal.decision === 'selected'
                  ? 'Final (Select)'
                  : decisionModal.decision === 'on_hold'
                  ? 'Hold'
                  : 'Reject'}
              </span>
            </h2>
            <p className="text-xs text-slate-500 mb-4">
              Candidate: <strong>{decisionModal.candidate.full_name}</strong> ({decisionModal.candidate.position})
            </p>
            <form onSubmit={handleDecisionSubmit} className="space-y-3 text-xs">
              <div>
                <label className="font-semibold text-slate-700 block mb-1">Management Feedback / Remarks</label>
                <textarea
                  rows={3}
                  placeholder="Enter evaluation notes or decision reason..."
                  value={decisionModal.feedback}
                  onChange={(e) =>
                    setDecisionModal({ ...decisionModal, feedback: e.target.value })
                  }
                  className="w-full px-3 py-2 border rounded-lg"
                />
              </div>
              <div className="flex justify-end gap-2 pt-3 border-t border-slate-100">
                <button
                  type="button"
                  onClick={() => setDecisionModal(null)}
                  className="px-3 py-1.5 border rounded-lg text-slate-600 hover:bg-slate-50"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={workflowSubmitting}
                  className={`px-4 py-1.5 text-white rounded-lg font-bold disabled:opacity-50 ${
                    decisionModal.decision === 'selected'
                      ? 'bg-emerald-600 hover:bg-emerald-700'
                      : decisionModal.decision === 'on_hold'
                      ? 'bg-amber-500 hover:bg-amber-600'
                      : 'bg-rose-600 hover:bg-rose-700'
                  }`}
                >
                  {workflowSubmitting ? 'Saving...' : 'Confirm Decision'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};
