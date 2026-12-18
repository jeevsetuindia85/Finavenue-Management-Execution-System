import React, { useState, useEffect } from 'react';
import {
  Search,
  RefreshCw,
  TrendingUp,
  Award,
  FileText,
  Upload,
  ExternalLink,
  GitCompare,
  Building2,
  UserCheck,
  Calendar,
  IndianRupee,
  PieChart,
  Layers,
  AlertCircle,
  CheckCircle2,
  Clock,
  Plus,
  X
} from 'lucide-react';
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  Legend,
  CartesianGrid
} from 'recharts';
import { MarketFund, MarketFundDetail } from '../../types';
import { api } from '../../services/api';

const fmtPct = (v?: number | null) => {
  if (v === undefined || v === null || Number.isNaN(v)) return null;
  return `${v > 0 ? '+' : ''}${v.toFixed(2)}%`;
};

const ReturnCell: React.FC<{ value?: number | null; bench?: number | null }> = ({ value, bench }) => {
  if (value === undefined || value === null) {
    return <span className="text-[11px] text-slate-400 italic">Undisclosed</span>;
  }
  const alpha = bench !== undefined && bench !== null ? value - bench : null;
  return (
    <div>
      <span className={`font-semibold tabular-nums ${value >= 0 ? 'text-emerald-700' : 'text-rose-600'}`}>
        {fmtPct(value)}
      </span>
      {alpha !== null && (
        <span className={`block text-[10px] tabular-nums ${alpha >= 0 ? 'text-teal-600' : 'text-amber-600'}`}>
          α {alpha > 0 ? '+' : ''}{alpha.toFixed(2)}%
        </span>
      )}
    </div>
  );
};

export const MarketFundsResearch: React.FC = () => {
  const [fundType, setFundType] = useState<'PMS' | 'AIF'>('PMS');
  const [funds, setFunds] = useState<MarketFund[]>([]);
  const [total, setTotal] = useState(0);
  const [pmsCount, setPmsCount] = useState(0);
  const [aifCount, setAifCount] = useState(0);
  const [lastSyncAt, setLastSyncAt] = useState<string | null>(null);
  const [latestPeriod, setLatestPeriod] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [syncing, setSyncing] = useState(false);

  // Filters
  const [search, setSearch] = useState('');
  const [category, setCategory] = useState('');
  const [strategy, setStrategy] = useState('');
  const [minAum, setMinAum] = useState<string>('');
  const [minVintage, setMinVintage] = useState<string>('');
  const [sortPeriod, setSortPeriod] = useState<string>('1y');

  // Detail modal & Document upload
  const [selectedFund, setSelectedFund] = useState<MarketFundDetail | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [detailTab, setDetailTab] = useState<'snapshot' | 'performance' | 'portfolio' | 'documents' | 'history'>('snapshot');

  const [uploadDocType, setUploadDocType] = useState('Factsheet');
  const [uploadTitle, setUploadTitle] = useState('');
  const [uploadPeriod, setUploadPeriod] = useState('');
  const [uploadFile, setUploadFile] = useState<File | null>(null);
  const [uploading, setUploading] = useState(false);
  const [uploadMsg, setUploadMsg] = useState<string | null>(null);

  // Comparison
  const [compareIds, setCompareIds] = useState<string[]>([]);
  const [compareFunds, setCompareFunds] = useState<MarketFund[] | null>(null);

  // Add manual fund modal
  const [showAddFund, setShowAddFund] = useState(false);
  const [newFundForm, setNewFundForm] = useState({
    fund_type: 'AIF',
    name: '',
    amc_name: '',
    fund_manager: '',
    category: 'CAT II AIF',
    strategy: 'Private Equity',
    aum_cr: '',
    min_investment: '₹1 Crore',
    benchmark_name: 'BSE 500 TRI',
    registration_number: '',
  });

  const fetchFunds = async () => {
    try {
      setLoading(true);
      const res = await api.getMarketFunds({
        fund_type: fundType,
        category: category || undefined,
        strategy: strategy || undefined,
        min_aum: minAum ? Number(minAum) : undefined,
        min_vintage: minVintage ? Number(minVintage) : undefined,
        sort_period: fundType === 'AIF' && sortPeriod === '1y' ? '1y' : sortPeriod,
        search: search.trim() || undefined,
        limit: 200,
      });
      setFunds(res.items || []);
      setTotal(res.total || 0);
      setPmsCount(res.pms_count || 0);
      setAifCount(res.aif_count || 0);
      setLastSyncAt(res.last_sync_at || null);
      setLatestPeriod(res.latest_reporting_period || null);
    } catch (err) {
      console.error('Failed to load market funds:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchFunds();
  }, [fundType, category, strategy, minAum, minVintage, sortPeriod]);

  const handleSearchSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    fetchFunds();
  };

  const handleSyncNow = async () => {
    try {
      setSyncing(true);
      const res = await api.syncMarketFunds(true);
      await fetchFunds();
      alert(`Regulatory sync complete! Updated ${res.pms_synced} PMS schemes and ${res.aif_synced} SEBI-registered AIFs.`);
    } catch (err: any) {
      alert(err?.response?.data?.detail || 'Sync failed. Please try again.');
    } finally {
      setSyncing(false);
    }
  };

  const openFundProfile = async (fundId: string) => {
    try {
      setDetailLoading(true);
      setDetailTab('snapshot');
      setUploadMsg(null);
      const detail = await api.getMarketFundDetail(fundId);
      setSelectedFund(detail);
    } catch (err) {
      console.error('Error loading fund profile:', err);
    } finally {
      setDetailLoading(false);
    }
  };

  const handleUploadDoc = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedFund || !uploadFile) return;
    try {
      setUploading(true);
      setUploadMsg(null);
      await api.uploadFundDocument(
        selectedFund.id,
        uploadFile,
        uploadDocType,
        uploadTitle.trim() || undefined,
        uploadPeriod.trim() || undefined
      );
      setUploadFile(null);
      setUploadTitle('');
      const updated = await api.getMarketFundDetail(selectedFund.id);
      setSelectedFund(updated);
      setUploadMsg('Official document uploaded and disclosed PDF figures synced!');
      await fetchFunds();
    } catch (err: any) {
      alert(err?.response?.data?.detail || 'Document upload failed.');
    } finally {
      setUploading(false);
    }
  };

  const toggleCompare = (id: string) => {
    setCompareIds((prev) =>
      prev.includes(id) ? prev.filter((x) => x !== id) : prev.length < 4 ? [...prev, id] : prev
    );
  };

  const openCompareModal = async () => {
    if (compareIds.length < 2) return;
    const data = await api.compareMarketFunds(compareIds);
    setCompareFunds(data);
  };

  const handleCreateFund = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await api.createMarketFund({
        ...newFundForm,
        aum_cr: newFundForm.aum_cr ? Number(newFundForm.aum_cr) : undefined,
      });
      setShowAddFund(false);
      setNewFundForm({
        fund_type: 'AIF',
        name: '',
        amc_name: '',
        fund_manager: '',
        category: 'CAT II AIF',
        strategy: 'Private Equity',
        aum_cr: '',
        min_investment: '₹1 Crore',
        benchmark_name: 'BSE 500 TRI',
        registration_number: '',
      });
      await fetchFunds();
    } catch (err: any) {
      alert(err?.response?.data?.detail || 'Failed to add fund.');
    }
  };

  const parseJsonSafe = <T,>(raw?: string | null, fallback: T | null = null): T | null => {
    if (!raw) return fallback;
    try {
      return JSON.parse(raw) as T;
    } catch {
      return fallback;
    }
  };

  return (
    <div className="space-y-5">
      {/* Intelligence Header Bar */}
      <div className="bg-gradient-to-r from-slate-900 via-slate-800 to-teal-950 rounded-2xl p-5 text-white shadow-lg flex flex-col lg:flex-row lg:items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2 mb-1">
            <span className="px-2 py-0.5 rounded bg-teal-500/20 text-teal-300 text-[10px] font-bold uppercase tracking-wider border border-teal-400/30">
              Verified Regulatory Data
            </span>
            {latestPeriod && (
              <span className="text-[11px] text-slate-300 flex items-center gap-1">
                <Clock size={11} className="text-teal-400" />
                Reporting Period: <strong>{latestPeriod}</strong>
              </span>
            )}
          </div>
          <h2 className="text-lg font-extrabold tracking-tight">
            India&apos;s SEBI-Registered AIF &amp; PMS Research Database
          </h2>
          <p className="text-xs text-slate-300 mt-0.5">
            Live APMI PMS performance ({pmsCount.toLocaleString()} approaches) &amp; SEBI AIF registry ({aifCount.toLocaleString()} registered funds) with automated monthly sync &amp; factsheet ingestion.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {compareIds.length >= 2 && (
            <button
              onClick={openCompareModal}
              className="px-3 py-2 bg-teal-500 hover:bg-teal-400 text-slate-900 rounded-xl text-xs font-bold flex items-center gap-1.5 transition"
            >
              <GitCompare size={14} /> Compare ({compareIds.length})
            </button>
          )}
          <button
            onClick={() => setShowAddFund(true)}
            className="px-3 py-2 bg-slate-800 hover:bg-slate-700 border border-slate-600 text-white rounded-xl text-xs font-semibold flex items-center gap-1.5 transition"
          >
            <Plus size={14} /> Add Fund / AIF
          </button>
          <button
            onClick={handleSyncNow}
            disabled={syncing}
            className="px-3.5 py-2 bg-white hover:bg-slate-100 text-slate-900 rounded-xl text-xs font-bold flex items-center gap-1.5 transition disabled:opacity-60"
          >
            <RefreshCw size={14} className={syncing ? 'animate-spin text-teal-600' : ''} />
            {syncing ? 'Syncing APMI & SEBI...' : 'Sync APMI & SEBI'}
          </button>
        </div>
      </div>

      {/* Ranking Switcher + Filters */}
      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-xs space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="inline-flex bg-slate-100 p-1 rounded-xl text-xs font-bold">
            <button
              onClick={() => {
                setFundType('PMS');
                setCategory('');
                setStrategy('');
              }}
              className={`px-4 py-1.5 rounded-lg transition flex items-center gap-1.5 ${
                fundType === 'PMS' ? 'bg-slate-900 text-white shadow-xs' : 'text-slate-600 hover:text-slate-900'
              }`}
            >
              <Award size={13} /> PMS Rankings ({pmsCount.toLocaleString()})
            </button>
            <button
              onClick={() => {
                setFundType('AIF');
                setCategory('');
                setStrategy('');
              }}
              className={`px-4 py-1.5 rounded-lg transition flex items-center gap-1.5 ${
                fundType === 'AIF' ? 'bg-slate-900 text-white shadow-xs' : 'text-slate-600 hover:text-slate-900'
              }`}
            >
              <Layers size={13} /> AIF Registry &amp; Rankings ({aifCount.toLocaleString()})
            </button>
          </div>

          <form onSubmit={handleSearchSubmit} className="flex items-center gap-2 flex-1 max-w-md">
            <div className="relative flex-1">
              <Search size={14} className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
              <input
                type="text"
                placeholder="Search fund, AMC, manager, or SEBI Reg No..."
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                className="w-full pl-8 pr-3 py-1.5 bg-slate-50 border border-slate-200 rounded-lg text-xs"
              />
            </div>
            <button
              type="submit"
              className="px-3 py-1.5 bg-slate-900 text-white rounded-lg text-xs font-semibold hover:bg-slate-800"
            >
              Search
            </button>
          </form>
        </div>

        {/* Multi-Filters Row */}
        <div className="grid grid-cols-2 md:grid-cols-5 gap-2.5 text-xs pt-2 border-t border-slate-100">
          <div>
            <label className="text-[10px] font-bold uppercase text-slate-400 block mb-1">Category</label>
            <select
              value={category}
              onChange={(e) => setCategory(e.target.value)}
              className="w-full px-2.5 py-1.5 bg-slate-50 border border-slate-200 rounded-lg"
            >
              <option value="">All Categories</option>
              {fundType === 'PMS' ? (
                <>
                  <option value="Discretionary PMS">Discretionary PMS</option>
                  <option value="Non-Discretionary PMS">Non-Discretionary PMS</option>
                </>
              ) : (
                <>
                  <option value="CAT I AIF">CAT I AIF</option>
                  <option value="CAT II AIF">CAT II AIF</option>
                  <option value="CAT III AIF">CAT III AIF</option>
                </>
              )}
            </select>
          </div>

          <div>
            <label className="text-[10px] font-bold uppercase text-slate-400 block mb-1">Strategy</label>
            <select
              value={strategy}
              onChange={(e) => setStrategy(e.target.value)}
              className="w-full px-2.5 py-1.5 bg-slate-50 border border-slate-200 rounded-lg"
            >
              <option value="">All Strategies</option>
              <option value="Equity">Equity</option>
              <option value="Debt">Debt</option>
              <option value="Hybrid">Hybrid</option>
              <option value="Multi Asset">Multi Asset</option>
              <option value="Private Equity">Private Equity</option>
              <option value="Venture Capital">Venture Capital</option>
              <option value="Long">Long / Hedge</option>
            </select>
          </div>

          <div>
            <label className="text-[10px] font-bold uppercase text-slate-400 block mb-1">Min AUM</label>
            <select
              value={minAum}
              onChange={(e) => setMinAum(e.target.value)}
              className="w-full px-2.5 py-1.5 bg-slate-50 border border-slate-200 rounded-lg"
            >
              <option value="">Any AUM</option>
              <option value="100">₹100+ Cr</option>
              <option value="500">₹500+ Cr</option>
              <option value="1000">₹1,000+ Cr</option>
              <option value="5000">₹5,000+ Cr</option>
            </select>
          </div>

          <div>
            <label className="text-[10px] font-bold uppercase text-slate-400 block mb-1">Fund Vintage</label>
            <select
              value={minVintage}
              onChange={(e) => setMinVintage(e.target.value)}
              className="w-full px-2.5 py-1.5 bg-slate-50 border border-slate-200 rounded-lg"
            >
              <option value="">Any Vintage</option>
              <option value="1">1+ Year</option>
              <option value="3">3+ Years</option>
              <option value="5">5+ Years</option>
            </select>
          </div>

          <div>
            <label className="text-[10px] font-bold uppercase text-slate-400 block mb-1">Rank By Period</label>
            <select
              value={sortPeriod}
              onChange={(e) => setSortPeriod(e.target.value)}
              className="w-full px-2.5 py-1.5 bg-slate-50 border border-slate-200 rounded-lg font-semibold"
            >
              <option value="1m">1 Month Return</option>
              <option value="3m">3 Months Return</option>
              <option value="6m">6 Months Return</option>
              <option value="1y">1 Year Return</option>
              <option value="3y">3 Years Return</option>
              <option value="5y">5 Years Return</option>
              <option value="itd">Since Inception (ITD)</option>
              <option value="aum">AUM (Highest)</option>
            </select>
          </div>
        </div>
      </div>

      {/* Rankings Table */}
      <div className="bg-white rounded-xl border border-slate-200 shadow-xs overflow-hidden">
        <div className="px-4 py-2.5 bg-slate-50 border-b border-slate-200 flex items-center justify-between text-xs text-slate-600">
          <span>
            Showing top <strong>{funds.length}</strong> of <strong>{total.toLocaleString()}</strong> matching{' '}
            {fundType} entries {lastSyncAt ? `• Synced ${new Date(lastSyncAt).toLocaleDateString()}` : ''}
          </span>
          <span className="text-[11px] text-slate-400">
            Missing / private disclosures are flagged as &ldquo;Undisclosed&rdquo; (never fabricated).
          </span>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs border-collapse">
            <thead>
              <tr className="bg-slate-50 text-slate-500 font-bold uppercase text-[10px] border-b border-slate-200">
                <th className="py-2.5 px-3">Rank</th>
                <th className="py-2.5 px-2">Cmp</th>
                <th className="py-2.5 px-3">Fund / Scheme &amp; AMC</th>
                <th className="py-2.5 px-3">Strategy</th>
                <th className="py-2.5 px-3 text-right">AUM (Cr)</th>
                <th className="py-2.5 px-3">Benchmark</th>
                <th className="py-2.5 px-3 text-right">1M</th>
                <th className="py-2.5 px-3 text-right">3M</th>
                <th className="py-2.5 px-3 text-right">6M</th>
                <th className="py-2.5 px-3 text-right">1Y</th>
                <th className="py-2.5 px-3 text-right">3Y</th>
                <th className="py-2.5 px-3 text-right">5Y</th>
                <th className="py-2.5 px-3 text-right">ITD</th>
                <th className="py-2.5 px-3 text-right">Profile</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {loading ? (
                <tr>
                  <td colSpan={14} className="py-12 text-center text-slate-400">
                    <RefreshCw className="w-5 h-5 animate-spin mx-auto text-teal-600 mb-2" />
                    Loading verified SEBI &amp; APMI fund database...
                  </td>
                </tr>
              ) : funds.length === 0 ? (
                <tr>
                  <td colSpan={14} className="py-12 text-center text-slate-400">
                    No schemes match the current filters. Try clicking &ldquo;Sync APMI &amp; SEBI&rdquo; or adjusting filters.
                  </td>
                </tr>
              ) : (
                funds.map((f, idx) => (
                  <tr key={f.id} className="hover:bg-slate-50/80 transition">
                    <td className="py-2.5 px-3 font-mono font-bold text-slate-500">#{idx + 1}</td>
                    <td className="py-2.5 px-2">
                      <input
                        type="checkbox"
                        checked={compareIds.includes(f.id)}
                        onChange={() => toggleCompare(f.id)}
                        title="Select to compare"
                      />
                    </td>
                    <td className="py-2.5 px-3 max-w-[260px]">
                      <button
                        onClick={() => openFundProfile(f.id)}
                        className="font-bold text-slate-900 hover:text-teal-700 text-left line-clamp-1"
                      >
                        {f.name}
                      </button>
                      <div className="text-[11px] text-slate-500 truncate">{f.amc_name}</div>
                      <div className="flex items-center gap-1.5 mt-0.5">
                        <span className="text-[9px] px-1.5 py-0.5 rounded bg-slate-100 text-slate-600 font-semibold">
                          {f.category}
                        </span>
                        {f.registration_number && (
                          <span className="text-[9px] font-mono text-teal-700">{f.registration_number}</span>
                        )}
                      </div>
                    </td>
                    <td className="py-2.5 px-3 text-slate-600">{f.strategy || 'Undisclosed'}</td>
                    <td className="py-2.5 px-3 text-right tabular-nums font-semibold">
                      {f.aum_cr !== undefined && f.aum_cr !== null ? (
                        `₹${f.aum_cr.toLocaleString('en-IN')}`
                      ) : (
                        <span className="text-slate-400 italic font-normal">Undisclosed</span>
                      )}
                    </td>
                    <td className="py-2.5 px-3 text-[11px] text-slate-600 max-w-[140px] truncate">
                      {f.benchmark_name || <span className="text-slate-400 italic">Undisclosed</span>}
                    </td>
                    <td className="py-2.5 px-3 text-right"><ReturnCell value={f.return_1m} bench={f.benchmark_1m} /></td>
                    <td className="py-2.5 px-3 text-right"><ReturnCell value={f.return_3m} bench={f.benchmark_3m} /></td>
                    <td className="py-2.5 px-3 text-right"><ReturnCell value={f.return_6m} bench={f.benchmark_6m} /></td>
                    <td className="py-2.5 px-3 text-right"><ReturnCell value={f.return_1y} bench={f.benchmark_1y} /></td>
                    <td className="py-2.5 px-3 text-right"><ReturnCell value={f.return_3y} bench={f.benchmark_3y} /></td>
                    <td className="py-2.5 px-3 text-right"><ReturnCell value={f.return_5y} bench={f.benchmark_5y} /></td>
                    <td className="py-2.5 px-3 text-right"><ReturnCell value={f.return_itd} bench={f.benchmark_itd} /></td>
                    <td className="py-2.5 px-3 text-right">
                      <button
                        onClick={() => openFundProfile(f.id)}
                        className="px-2.5 py-1 bg-slate-900 hover:bg-teal-600 text-white rounded-lg text-[11px] font-semibold transition"
                      >
                        Profile
                      </button>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* Fund Detail Profile Modal */}
      {(selectedFund || detailLoading) && (
        <div className="fixed inset-0 z-50 bg-slate-900/60 backdrop-blur-xs flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl max-w-5xl w-full max-h-[92vh] overflow-y-auto shadow-2xl border border-slate-200 p-6">
            {detailLoading && !selectedFund ? (
              <div className="py-20 text-center text-slate-500 text-xs">
                <RefreshCw className="w-6 h-6 animate-spin mx-auto text-teal-600 mb-2" />
                Enriching live regulatory profile from APMI / SEBI...
              </div>
            ) : selectedFund && (
              <div className="space-y-5">
                {/* Profile Header */}
                <div className="flex items-start justify-between gap-4 pb-4 border-b border-slate-200">
                  <div>
                    <div className="flex flex-wrap items-center gap-2 mb-1">
                      <span className="px-2 py-0.5 rounded bg-slate-900 text-white text-[10px] font-bold uppercase">
                        {selectedFund.fund_type}
                      </span>
                      <span className="px-2 py-0.5 rounded bg-teal-50 text-teal-700 border border-teal-200 text-[10px] font-bold">
                        {selectedFund.category}
                      </span>
                      {selectedFund.strategy && (
                        <span className="px-2 py-0.5 rounded bg-slate-100 text-slate-700 text-[10px] font-semibold">
                          {selectedFund.strategy}
                        </span>
                      )}
                      {selectedFund.registration_number && (
                        <span className="text-[11px] font-mono text-slate-600">{selectedFund.registration_number}</span>
                      )}
                    </div>
                    <h2 className="text-xl font-extrabold text-slate-900">{selectedFund.name}</h2>
                    <p className="text-xs text-slate-500 mt-0.5">
                      AMC / Manager: <strong>{selectedFund.amc_name}</strong> &middot; Source:{' '}
                      {selectedFund.data_source_url ? (
                        <a
                          href={selectedFund.data_source_url}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="text-teal-600 hover:underline font-semibold inline-flex items-center gap-0.5"
                        >
                          {selectedFund.data_source_name} <ExternalLink size={10} />
                        </a>
                      ) : (
                        selectedFund.data_source_name
                      )}{' '}
                      &middot; Updated: {new Date(selectedFund.last_updated_at).toLocaleDateString()}
                    </p>
                  </div>
                  <button
                    onClick={() => setSelectedFund(null)}
                    className="p-1.5 text-slate-400 hover:text-slate-700 rounded-lg hover:bg-slate-100"
                  >
                    <X size={18} />
                  </button>
                </div>

                {/* Inner Profile Tabs */}
                <div className="flex flex-wrap gap-2 bg-slate-100 p-1 rounded-xl text-xs font-semibold">
                  {[
                    { id: 'snapshot', label: '1. Snapshot' },
                    { id: 'performance', label: '2. Performance Dashboard' },
                    { id: 'portfolio', label: '3. Sector, Market Cap & Holdings' },
                    { id: 'documents', label: `4. Official Documents & Upload (${selectedFund.documents.length})` },
                    { id: 'history', label: `5. Historical Snapshots (${selectedFund.history_snapshots.length})` },
                  ].map((t) => (
                    <button
                      key={t.id}
                      onClick={() => setDetailTab(t.id as any)}
                      className={`px-3 py-1.5 rounded-lg transition ${
                        detailTab === t.id ? 'bg-white text-slate-900 shadow-xs' : 'text-slate-600 hover:text-slate-900'
                      }`}
                    >
                      {t.label}
                    </button>
                  ))}
                </div>

                {/* TAB 1: SNAPSHOT */}
                {detailTab === 'snapshot' && (
                  <div className="space-y-4 text-xs">
                    <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
                      {[
                        { label: 'Fund Manager', value: selectedFund.fund_manager || 'Undisclosed', icon: UserCheck },
                        { label: 'Launch / Reg Date', value: selectedFund.launch_date || 'Undisclosed', icon: Calendar },
                        { label: 'AUM (INR Cr.)', value: selectedFund.aum_cr != null ? `₹${selectedFund.aum_cr.toLocaleString('en-IN')} Cr` : 'Undisclosed', icon: IndianRupee },
                        { label: 'Minimum Investment', value: selectedFund.min_investment || 'Undisclosed', icon: Building2 },
                        { label: 'Benchmark', value: selectedFund.benchmark_name || 'Undisclosed', icon: TrendingUp },
                        { label: 'Vintage / Age', value: selectedFund.vintage_years != null ? `${selectedFund.vintage_years} Years` : 'Undisclosed', icon: Clock },
                        { label: '1Y Portfolio Turnover', value: selectedFund.turnover_ratio_1y || 'Undisclosed', icon: RefreshCw },
                        { label: 'Reporting Period', value: selectedFund.reporting_period || 'Latest', icon: FileText },
                      ].map((item) => {
                        const Icon = item.icon;
                        return (
                          <div key={item.label} className="p-3 bg-slate-50 rounded-xl border border-slate-200">
                            <div className="text-[10px] font-bold uppercase text-slate-400 flex items-center gap-1 mb-1">
                              <Icon size={11} className="text-teal-600" /> {item.label}
                            </div>
                            <div className="font-bold text-slate-900">{item.value}</div>
                          </div>
                        );
                      })}
                    </div>

                    <div className="p-4 bg-slate-50 rounded-xl border border-slate-200 space-y-2">
                      <div>
                        <span className="text-[10px] font-bold uppercase text-slate-400 block">Fee Structure &amp; Exit Load</span>
                        <p className="font-medium text-slate-800 mt-0.5">{selectedFund.fee_structure || 'Undisclosed in public summary (Upload PPM / Factsheet to record)'}</p>
                      </div>
                      {selectedFund.purpose_summary && (
                        <div className="pt-2 border-t border-slate-200">
                          <span className="text-[10px] font-bold uppercase text-slate-400 block">Investment Objective / Strategy Notes</span>
                          <p className="text-slate-700 mt-0.5 leading-relaxed">{selectedFund.purpose_summary}</p>
                        </div>
                      )}
                    </div>
                  </div>
                )}

                {/* TAB 2: PERFORMANCE DASHBOARD */}
                {detailTab === 'performance' && (
                  <div className="space-y-5 text-xs">
                    {(() => {
                      const periods = [
                        { label: '1 Month', fund: selectedFund.return_1m, bench: selectedFund.benchmark_1m, post: null },
                        { label: '3 Months', fund: selectedFund.return_3m, bench: selectedFund.benchmark_3m, post: null },
                        { label: '6 Months', fund: selectedFund.return_6m, bench: selectedFund.benchmark_6m, post: null },
                        { label: '12 Months', fund: selectedFund.return_12m ?? selectedFund.return_1y, bench: selectedFund.benchmark_1y, post: selectedFund.post_tax_1y },
                        { label: 'YTD', fund: selectedFund.return_ytd, bench: null, post: null },
                        { label: '1 Year', fund: selectedFund.return_1y, bench: selectedFund.benchmark_1y, post: selectedFund.post_tax_1y },
                        { label: '3 Years', fund: selectedFund.return_3y, bench: selectedFund.benchmark_3y, post: selectedFund.post_tax_3y },
                        { label: '5 Years', fund: selectedFund.return_5y, bench: selectedFund.benchmark_5y, post: selectedFund.post_tax_5y },
                        { label: 'Since Inception (ITD)', fund: selectedFund.return_itd, bench: selectedFund.benchmark_itd, post: selectedFund.post_tax_itd },
                      ];
                      const chartData = periods
                        .filter((p) => p.fund !== null && p.fund !== undefined)
                        .map((p) => ({
                          period: p.label,
                          Fund: p.fund,
                          Benchmark: p.bench ?? undefined,
                        }));

                      return (
                        <>
                          <div className="overflow-x-auto border border-slate-200 rounded-xl">
                            <table className="w-full text-left border-collapse">
                              <thead className="bg-slate-50 text-[10px] font-bold uppercase text-slate-500 border-b border-slate-200">
                                <tr>
                                  <th className="py-2.5 px-4">Horizon</th>
                                  <th className="py-2.5 px-4 text-right">Pre-Tax Return</th>
                                  <th className="py-2.5 px-4 text-right">Post-Tax Return</th>
                                  <th className="py-2.5 px-4 text-right">Benchmark TRI ({selectedFund.benchmark_name || 'N/A'})</th>
                                  <th className="py-2.5 px-4 text-right">Excess Return (Alpha)</th>
                                </tr>
                              </thead>
                              <tbody className="divide-y divide-slate-100">
                                {periods.map((p) => {
                                  const alpha = p.fund != null && p.bench != null ? p.fund - p.bench : null;
                                  return (
                                    <tr key={p.label} className="hover:bg-slate-50">
                                      <td className="py-2.5 px-4 font-bold text-slate-800">{p.label}</td>
                                      <td className="py-2.5 px-4 text-right tabular-nums font-bold">
                                        {p.fund != null ? fmtPct(p.fund) : <span className="text-slate-400 font-normal italic">Undisclosed</span>}
                                      </td>
                                      <td className="py-2.5 px-4 text-right tabular-nums">
                                        {p.post != null ? fmtPct(p.post) : <span className="text-slate-400 italic">Undisclosed</span>}
                                      </td>
                                      <td className="py-2.5 px-4 text-right tabular-nums text-slate-600">
                                        {p.bench != null ? fmtPct(p.bench) : <span className="text-slate-400 italic">Undisclosed</span>}
                                      </td>
                                      <td className="py-2.5 px-4 text-right tabular-nums font-bold">
                                        {alpha != null ? (
                                          <span className={alpha >= 0 ? 'text-emerald-600' : 'text-rose-600'}>
                                            {alpha > 0 ? '+' : ''}{alpha.toFixed(2)}%
                                          </span>
                                        ) : (
                                          <span className="text-slate-400 font-normal italic">—</span>
                                        )}
                                      </td>
                                    </tr>
                                  );
                                })}
                              </tbody>
                            </table>
                          </div>

                          {chartData.length > 0 && (
                            <div className="bg-slate-50 border border-slate-200 rounded-xl p-4">
                              <h4 className="font-bold text-slate-800 mb-3">Fund vs Benchmark TRI Comparison (%)</h4>
                              <div className="h-64 w-full">
                                <ResponsiveContainer width="100%" height="100%">
                                  <BarChart data={chartData}>
                                    <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#E2E8F0" />
                                    <XAxis dataKey="period" tick={{ fontSize: 10 }} />
                                    <YAxis tick={{ fontSize: 10 }} unit="%" />
                                    <Tooltip />
                                    <Legend wrapperStyle={{ fontSize: 11 }} />
                                    <Bar dataKey="Fund" fill="#0D9488" radius={[4, 4, 0, 0]} />
                                    <Bar dataKey="Benchmark" fill="#64748B" radius={[4, 4, 0, 0]} />
                                  </BarChart>
                                </ResponsiveContainer>
                              </div>
                            </div>
                          )}
                        </>
                      );
                    })()}
                  </div>
                )}

                {/* TAB 3: SECTOR, MARKET CAP & TOP HOLDINGS */}
                {detailTab === 'portfolio' && (
                  <div className="space-y-4 text-xs">
                    {(() => {
                      const sectors = parseJsonSafe<Array<{ sector: string; pct: number }>>(selectedFund.sector_allocation_json, []);
                      const mcap = parseJsonSafe<Record<string, number>>(selectedFund.market_cap_json, null);
                      const holdings = parseJsonSafe<Array<{ company: string; sector?: string; pct: number }>>(selectedFund.top_holdings_json, []);

                      return (
                        <>
                          {/* Market Cap Classification */}
                          <div className="p-4 bg-slate-50 rounded-xl border border-slate-200">
                            <h4 className="font-bold text-slate-900 mb-2 flex items-center gap-1.5">
                              <PieChart size={14} className="text-teal-600" /> Market Cap Classification &amp; Cash
                            </h4>
                            {mcap ? (
                              <div className="grid grid-cols-2 sm:grid-cols-5 gap-3">
                                {[
                                  { k: 'large_cap', l: 'Large-Cap' },
                                  { k: 'mid_cap', l: 'Mid-Cap' },
                                  { k: 'small_cap', l: 'Small-Cap' },
                                  { k: 'unlisted', l: 'Unlisted' },
                                  { k: 'cash', l: 'Cash / Eq.' },
                                ].map((item) => (
                                  <div key={item.k} className="p-2.5 bg-white rounded-lg border border-slate-200">
                                    <span className="text-[10px] text-slate-400 uppercase font-bold block">{item.l}</span>
                                    <span className="text-base font-extrabold text-slate-900">
                                      {mcap[item.k] != null ? `${mcap[item.k]}%` : 'Undisclosed'}
                                    </span>
                                  </div>
                                ))}
                              </div>
                            ) : (
                              <p className="text-slate-500 italic flex items-center gap-1.5">
                                <AlertCircle size={13} className="text-amber-500" />
                                Undisclosed in regulatory summary table — upload the latest Monthly Factsheet in Tab 4 to auto-extract Market Cap exposure.
                              </p>
                            )}
                          </div>

                          {/* Sector Classification */}
                          <div className="p-4 bg-slate-50 rounded-xl border border-slate-200">
                            <h4 className="font-bold text-slate-900 mb-2">Sector-Wise Exposure</h4>
                            {sectors && sectors.length > 0 ? (
                              <div className="space-y-2">
                                {sectors.map((s) => (
                                  <div key={s.sector} className="flex items-center gap-3">
                                    <span className="w-40 font-medium text-slate-700 truncate">{s.sector}</span>
                                    <div className="flex-1 bg-slate-200 h-2 rounded-full overflow-hidden">
                                      <div className="bg-teal-600 h-full rounded-full" style={{ width: `${Math.min(s.pct, 100)}%` }} />
                                    </div>
                                    <span className="w-12 text-right font-bold tabular-nums">{s.pct}%</span>
                                  </div>
                                ))}
                              </div>
                            ) : (
                              <p className="text-slate-500 italic">
                                Undisclosed in regulatory summary — upload the latest Official Factsheet / Portfolio Disclosure PDF in Tab 4.
                              </p>
                            )}
                          </div>

                          {/* Top 10 Holdings */}
                          <div className="p-4 bg-slate-50 rounded-xl border border-slate-200">
                            <div className="flex items-center justify-between mb-2">
                              <h4 className="font-bold text-slate-900">Top 10 Holdings &amp; Concentration</h4>
                              <span className="text-[11px] text-slate-500">
                                Cash: {selectedFund.cash_position_pct != null ? `${selectedFund.cash_position_pct}%` : 'Undisclosed'} &middot; Top 10 Concentration:{' '}
                                {selectedFund.top10_concentration_pct != null ? `${selectedFund.top10_concentration_pct}%` : 'Undisclosed'}
                              </span>
                            </div>
                            {holdings && holdings.length > 0 ? (
                              <table className="w-full text-left bg-white rounded-lg border border-slate-200">
                                <thead className="bg-slate-100 text-[10px] font-bold uppercase text-slate-500">
                                  <tr>
                                    <th className="py-2 px-3">#</th>
                                    <th className="py-2 px-3">Stock / Security</th>
                                    <th className="py-2 px-3">Sector</th>
                                    <th className="py-2 px-3 text-right">Allocation (%)</th>
                                  </tr>
                                </thead>
                                <tbody className="divide-y divide-slate-100">
                                  {holdings.map((h, i) => (
                                    <tr key={i}>
                                      <td className="py-2 px-3 font-mono text-slate-400">{i + 1}</td>
                                      <td className="py-2 px-3 font-bold text-slate-800">{h.company}</td>
                                      <td className="py-2 px-3 text-slate-500">{h.sector || '—'}</td>
                                      <td className="py-2 px-3 text-right font-bold tabular-nums">{h.pct}%</td>
                                    </tr>
                                  ))}
                                </tbody>
                              </table>
                            ) : (
                              <p className="text-slate-500 italic">
                                Undisclosed in APMI/SEBI summary — upload Monthly Factsheet / Portfolio Disclosure PDF in Tab 4.
                              </p>
                            )}
                          </div>
                        </>
                      );
                    })()}
                  </div>
                )}

                {/* TAB 4: OFFICIAL DOCUMENTS & UPLOAD */}
                {detailTab === 'documents' && (
                  <div className="space-y-4 text-xs">
                    {/* Manual Upload Box */}
                    <form onSubmit={handleUploadDoc} className="p-4 bg-teal-50/50 border-2 border-dashed border-teal-300 rounded-xl space-y-3">
                      <div className="flex items-center gap-2 font-bold text-slate-900">
                        <Upload size={15} className="text-teal-600" />
                        Upload Official Document (PPM / Factsheet / Portfolio Disclosure)
                      </div>
                      <p className="text-[11px] text-slate-600">
                        Uploading a PDF factsheet automatically parses disclosed Returns, AUM, Sector Weights, and Market Cap split into this fund profile.
                      </p>
                      <div className="grid grid-cols-1 md:grid-cols-4 gap-2.5">
                        <select
                          value={uploadDocType}
                          onChange={(e) => setUploadDocType(e.target.value)}
                          className="px-2.5 py-2 bg-white border border-slate-200 rounded-lg"
                        >
                          <option value="Factsheet">Monthly / Quarterly Factsheet</option>
                          <option value="PPM">PPM (Private Placement Memo)</option>
                          <option value="Portfolio Disclosure">Portfolio Disclosure</option>
                          <option value="Other">Other Official Document</option>
                        </select>
                        <input
                          type="text"
                          placeholder="Document title (optional)"
                          value={uploadTitle}
                          onChange={(e) => setUploadTitle(e.target.value)}
                          className="px-2.5 py-2 bg-white border border-slate-200 rounded-lg"
                        />
                        <input
                          type="text"
                          placeholder="Period e.g. Dec-2026"
                          value={uploadPeriod}
                          onChange={(e) => setUploadPeriod(e.target.value)}
                          className="px-2.5 py-2 bg-white border border-slate-200 rounded-lg"
                        />
                        <input
                          type="file"
                          required
                          accept=".pdf,.xlsx,.csv,.docx"
                          onChange={(e) => setUploadFile(e.target.files?.[0] || null)}
                          className="px-2 py-1.5 bg-white border border-slate-200 rounded-lg"
                        />
                      </div>
                      <div className="flex items-center justify-between">
                        {uploadMsg ? (
                          <span className="text-emerald-700 font-semibold flex items-center gap-1">
                            <CheckCircle2 size={13} /> {uploadMsg}
                          </span>
                        ) : <span />}
                        <button
                          type="submit"
                          disabled={uploading || !uploadFile}
                          className="px-4 py-2 bg-teal-600 hover:bg-teal-700 text-white rounded-lg font-bold disabled:opacity-50"
                        >
                          {uploading ? 'Uploading & Parsing...' : 'Upload & Attach Document'}
                        </button>
                      </div>
                    </form>

                    {/* Documents List */}
                    <div className="divide-y divide-slate-100 border border-slate-200 rounded-xl">
                      {selectedFund.documents.length === 0 ? (
                        <div className="p-6 text-center text-slate-400">No official documents linked yet.</div>
                      ) : (
                        selectedFund.documents.map((doc) => (
                          <div key={doc.id} className="p-3.5 flex items-center justify-between gap-3">
                            <div>
                              <div className="flex items-center gap-2">
                                <span className="px-2 py-0.5 rounded bg-slate-100 text-slate-700 font-bold text-[10px]">
                                  {doc.doc_type}
                                </span>
                                <span className="font-bold text-slate-900">{doc.title}</span>
                              </div>
                              <div className="text-[11px] text-slate-400 mt-0.5">
                                {doc.reporting_date ? `Period: ${doc.reporting_date} • ` : ''}Added {new Date(doc.created_at).toLocaleDateString()}
                              </div>
                            </div>
                            <a
                              href={doc.file_url || doc.source_url || '#'}
                              target="_blank"
                              rel="noopener noreferrer"
                              className="px-3 py-1.5 bg-slate-900 hover:bg-teal-600 text-white rounded-lg text-[11px] font-semibold flex items-center gap-1 shrink-0"
                            >
                              {doc.file_url ? 'Download' : 'Open Official Link'} <ExternalLink size={11} />
                            </a>
                          </div>
                        ))
                      )}
                    </div>
                  </div>
                )}

                {/* TAB 5: HISTORICAL SNAPSHOTS */}
                {detailTab === 'history' && (
                  <div className="text-xs border border-slate-200 rounded-xl overflow-x-auto">
                    {selectedFund.history_snapshots.length === 0 ? (
                      <div className="p-8 text-center text-slate-400">No historical snapshots logged yet.</div>
                    ) : (
                      <table className="w-full text-left border-collapse">
                        <thead className="bg-slate-50 text-[10px] font-bold uppercase text-slate-500 border-b border-slate-200">
                          <tr>
                            <th className="py-2.5 px-3">Reporting Period</th>
                            <th className="py-2.5 px-3 text-right">AUM (Cr)</th>
                            <th className="py-2.5 px-3 text-right">1M</th>
                            <th className="py-2.5 px-3 text-right">3M</th>
                            <th className="py-2.5 px-3 text-right">6M</th>
                            <th className="py-2.5 px-3 text-right">1Y</th>
                            <th className="py-2.5 px-3 text-right">3Y</th>
                            <th className="py-2.5 px-3 text-right">5Y</th>
                            <th className="py-2.5 px-3">Source</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-slate-100">
                          {selectedFund.history_snapshots.map((h) => (
                            <tr key={h.id}>
                              <td className="py-2.5 px-3 font-bold text-slate-800">{h.reporting_period}</td>
                              <td className="py-2.5 px-3 text-right tabular-nums">{h.aum_cr != null ? `₹${h.aum_cr}` : '—'}</td>
                              <td className="py-2.5 px-3 text-right tabular-nums">{fmtPct(h.return_1m) || '—'}</td>
                              <td className="py-2.5 px-3 text-right tabular-nums">{fmtPct(h.return_3m) || '—'}</td>
                              <td className="py-2.5 px-3 text-right tabular-nums">{fmtPct(h.return_6m) || '—'}</td>
                              <td className="py-2.5 px-3 text-right tabular-nums">{fmtPct(h.return_1y) || '—'}</td>
                              <td className="py-2.5 px-3 text-right tabular-nums">{fmtPct(h.return_3y) || '—'}</td>
                              <td className="py-2.5 px-3 text-right tabular-nums">{fmtPct(h.return_5y) || '—'}</td>
                              <td className="py-2.5 px-3 text-slate-500">{h.source_name || 'Regulatory Sync'}</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    )}
                  </div>
                )}
              </div>
            )}
          </div>
        </div>
      )}

      {/* Side-by-Side Comparison Modal */}
      {compareFunds && (
        <div className="fixed inset-0 z-50 bg-slate-900/60 backdrop-blur-xs flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl max-w-5xl w-full max-h-[90vh] overflow-y-auto p-6 shadow-2xl border border-slate-200">
            <div className="flex items-center justify-between pb-3 border-b border-slate-200 mb-4">
              <h3 className="text-base font-bold text-slate-900 flex items-center gap-2">
                <GitCompare size={16} className="text-teal-600" /> Side-by-Side Fund Comparison
              </h3>
              <button onClick={() => setCompareFunds(null)} className="text-slate-400 hover:text-slate-700">
                <X size={18} />
              </button>
            </div>
            <div className="overflow-x-auto text-xs">
              <table className="w-full text-left border-collapse">
                <thead>
                  <tr className="bg-slate-50 border-b border-slate-200">
                    <th className="py-2.5 px-3">Metric</th>
                    {compareFunds.map((f) => (
                      <th key={f.id} className="py-2.5 px-3 font-bold text-slate-900">{f.name}</th>
                    ))}
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {[
                    { label: 'AMC / Provider', fn: (f: MarketFund) => f.amc_name },
                    { label: 'Category & Strategy', fn: (f: MarketFund) => `${f.category} (${f.strategy || 'N/A'})` },
                    { label: 'AUM (INR Cr.)', fn: (f: MarketFund) => (f.aum_cr != null ? `₹${f.aum_cr}` : 'Undisclosed') },
                    { label: 'Benchmark', fn: (f: MarketFund) => f.benchmark_name || 'Undisclosed' },
                    { label: '1 Month', fn: (f: MarketFund) => fmtPct(f.return_1m) || 'Undisclosed' },
                    { label: '3 Months', fn: (f: MarketFund) => fmtPct(f.return_3m) || 'Undisclosed' },
                    { label: '6 Months', fn: (f: MarketFund) => fmtPct(f.return_6m) || 'Undisclosed' },
                    { label: '1 Year', fn: (f: MarketFund) => fmtPct(f.return_1y) || 'Undisclosed' },
                    { label: '3 Years', fn: (f: MarketFund) => fmtPct(f.return_3y) || 'Undisclosed' },
                    { label: '5 Years', fn: (f: MarketFund) => fmtPct(f.return_5y) || 'Undisclosed' },
                    { label: 'Since Inception', fn: (f: MarketFund) => fmtPct(f.return_itd) || 'Undisclosed' },
                  ].map((row) => (
                    <tr key={row.label}>
                      <td className="py-2 px-3 font-semibold text-slate-600">{row.label}</td>
                      {compareFunds.map((f) => (
                        <td key={f.id} className="py-2 px-3 font-medium text-slate-900">{row.fn(f)}</td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}

      {/* Add Fund / AIF Modal */}
      {showAddFund && (
        <div className="fixed inset-0 z-50 bg-slate-900/50 backdrop-blur-xs flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl max-w-md w-full p-6 shadow-2xl border border-slate-200">
            <h3 className="text-base font-bold text-slate-900 mb-3">Add AIF / PMS Scheme</h3>
            <form onSubmit={handleCreateFund} className="space-y-3 text-xs">
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="font-semibold text-slate-700 block mb-1">Type</label>
                  <select
                    value={newFundForm.fund_type}
                    onChange={(e) => setNewFundForm({ ...newFundForm, fund_type: e.target.value })}
                    className="w-full px-3 py-2 border rounded-lg"
                  >
                    <option value="AIF">AIF</option>
                    <option value="PMS">PMS</option>
                  </select>
                </div>
                <div>
                  <label className="font-semibold text-slate-700 block mb-1">Category</label>
                  <select
                    value={newFundForm.category}
                    onChange={(e) => setNewFundForm({ ...newFundForm, category: e.target.value })}
                    className="w-full px-3 py-2 border rounded-lg"
                  >
                    <option value="CAT I AIF">CAT I AIF</option>
                    <option value="CAT II AIF">CAT II AIF</option>
                    <option value="CAT III AIF">CAT III AIF</option>
                    <option value="Discretionary PMS">Discretionary PMS</option>
                    <option value="Non-Discretionary PMS">Non-Discretionary PMS</option>
                  </select>
                </div>
              </div>
              <div>
                <label className="font-semibold text-slate-700 block mb-1">Fund / Scheme Name *</label>
                <input
                  type="text"
                  required
                  value={newFundForm.name}
                  onChange={(e) => setNewFundForm({ ...newFundForm, name: e.target.value })}
                  className="w-full px-3 py-2 border rounded-lg"
                />
              </div>
              <div>
                <label className="font-semibold text-slate-700 block mb-1">AMC / Investment Manager *</label>
                <input
                  type="text"
                  required
                  value={newFundForm.amc_name}
                  onChange={(e) => setNewFundForm({ ...newFundForm, amc_name: e.target.value })}
                  className="w-full px-3 py-2 border rounded-lg"
                />
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="font-semibold text-slate-700 block mb-1">SEBI Reg No.</label>
                  <input
                    type="text"
                    placeholder="IN/AIF2/..."
                    value={newFundForm.registration_number}
                    onChange={(e) => setNewFundForm({ ...newFundForm, registration_number: e.target.value })}
                    className="w-full px-3 py-2 border rounded-lg"
                  />
                </div>
                <div>
                  <label className="font-semibold text-slate-700 block mb-1">AUM (Cr.)</label>
                  <input
                    type="number"
                    step="0.01"
                    value={newFundForm.aum_cr}
                    onChange={(e) => setNewFundForm({ ...newFundForm, aum_cr: e.target.value })}
                    className="w-full px-3 py-2 border rounded-lg"
                  />
                </div>
              </div>
              <div className="flex justify-end gap-2 pt-3 border-t border-slate-100">
                <button
                  type="button"
                  onClick={() => setShowAddFund(false)}
                  className="px-3 py-1.5 border rounded-lg text-slate-600"
                >
                  Cancel
                </button>
                <button type="submit" className="px-4 py-1.5 bg-slate-900 text-white rounded-lg font-bold">
                  Save Scheme
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};
