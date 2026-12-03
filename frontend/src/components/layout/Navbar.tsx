import { useState, useEffect } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { FlaskConical, Menu, X, Clock, User, LogOut } from 'lucide-react';
import AuthModal from '../AuthModal';
import HistoryDrawer from '../HistoryDrawer';
import { authService } from '../../services/api';

const navLinks = [
  { label: 'Interaction Checker', href: '/' },
  { label: 'Analysis Workbench', href: '/analyze' },
  { label: 'History', href: '/history' },
  { label: 'Methodology', href: '/#methodology' },
  { label: 'Sources', href: '/#data-sources' },
];

export default function Navbar() {
  const [mobileOpen, setMobileOpen] = useState(false);
  const [authOpen, setAuthOpen] = useState(false);
  const [historyOpen, setHistoryOpen] = useState(false);
  const [user, setUser] = useState<any>(authService.getCurrentUser());
  const location = useLocation();
  const navigate = useNavigate();

  useEffect(() => {
    setMobileOpen(false);
  }, [location]);

  const handleLogout = () => {
    authService.logout();
    setUser(null);
  };

  const isActive = (href: string) => {
    if (href === '/') return location.pathname === '/';
    if (href.startsWith('/#')) return false;
    return location.pathname.startsWith(href);
  };

  return (
    <>
      <header className="sticky top-0 z-40 bg-white/95 backdrop-blur-sm border-b border-slate-200 print:hidden">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="flex items-center justify-between h-16 gap-4">
            {/* Brand */}
            <Link to="/" className="flex items-center gap-2.5 flex-shrink-0">
              <div className="w-8 h-8 rounded-md bg-blue-700 flex items-center justify-center text-white">
                <FlaskConical className="w-4 h-4" />
              </div>
              <div className="leading-tight">
                <span className="font-display text-sm font-bold text-slate-900 tracking-tight block">
                  PharmacoFood
                </span>
                <span className="text-[11px] text-slate-500 font-medium block">
                  Interaction Reference
                </span>
              </div>
            </Link>

            {/* Desktop Nav */}
            <nav aria-label="Primary" className="hidden lg:flex items-center gap-1">
              {navLinks.map((link) => {
                const active = isActive(link.href);
                return (
                  <Link
                    key={link.label}
                    to={link.href}
                    className={`px-3 py-2 rounded-md text-sm font-medium transition-colors ${
                      active
                        ? 'text-blue-700 bg-blue-50'
                        : 'text-slate-600 hover:text-slate-900 hover:bg-slate-100'
                    }`}
                  >
                    {link.label}
                  </Link>
                );
              })}
            </nav>

            {/* Desktop Actions */}
            <div className="hidden lg:flex items-center gap-2">
              <button
                type="button"
                onClick={() => setHistoryOpen(true)}
                className="btn-secondary"
              >
                <Clock className="w-3.5 h-3.5 text-slate-500" />
                Recent Logs
              </button>

              {user ? (
                <div className="flex items-center gap-1.5 pl-2 border-l border-slate-200">
                  <div className="flex items-center gap-1.5 text-xs font-medium text-slate-700 bg-slate-100 px-2.5 py-1.5 rounded-md border border-slate-200">
                    <User className="w-3.5 h-3.5 text-blue-700" />
                    <span>{user.full_name || user.email.split('@')[0]}</span>
                  </div>
                  <button
                    type="button"
                    onClick={handleLogout}
                    title="Sign Out"
                    aria-label="Sign Out"
                    className="p-2 text-slate-500 hover:text-red-700 rounded-md hover:bg-red-50 transition-colors"
                  >
                    <LogOut className="w-4 h-4" />
                  </button>
                </div>
              ) : (
                <button
                  type="button"
                  onClick={() => setAuthOpen(true)}
                  className="btn-secondary"
                >
                  <User className="w-3.5 h-3.5 text-slate-500" />
                  Sign In
                </button>
              )}

              <Link to="/analyze" className="btn-primary py-2 px-3.5 text-xs">
                Run Screening
              </Link>
            </div>

            {/* Mobile Menu Toggle */}
            <button
              type="button"
              onClick={() => setMobileOpen(!mobileOpen)}
              aria-label={mobileOpen ? 'Close navigation menu' : 'Open navigation menu'}
              aria-expanded={mobileOpen}
              className="lg:hidden p-2 rounded-md text-slate-600 hover:text-slate-900 hover:bg-slate-100 transition-colors"
            >
              {mobileOpen ? <X className="w-5 h-5" /> : <Menu className="w-5 h-5" />}
            </button>
          </div>
        </div>

        {/* Mobile Menu */}
        {mobileOpen && (
          <div className="lg:hidden bg-white border-t border-slate-200 animate-fade-in-down">
            <div className="px-4 py-3 space-y-1">
              {navLinks.map((link) => (
                <Link
                  key={link.label}
                  to={link.href}
                  className={`block px-3 py-2 rounded-md text-sm font-medium ${
                    isActive(link.href)
                      ? 'bg-blue-50 text-blue-700'
                      : 'text-slate-700 hover:bg-slate-100'
                  }`}
                >
                  {link.label}
                </Link>
              ))}
              <div className="h-px bg-slate-200 my-2" />
              <button
                type="button"
                onClick={() => {
                  setMobileOpen(false);
                  setHistoryOpen(true);
                }}
                className="w-full flex items-center gap-2 px-3 py-2 text-sm font-medium text-slate-700 hover:bg-slate-100 rounded-md"
              >
                <Clock className="w-4 h-4 text-slate-500" />
                Recent Logs
              </button>
              {user ? (
                <button
                  type="button"
                  onClick={handleLogout}
                  className="w-full text-left px-3 py-2 text-sm font-medium text-red-700 hover:bg-red-50 rounded-md flex items-center gap-2"
                >
                  <LogOut className="w-4 h-4" />
                  Sign Out ({user.email})
                </button>
              ) : (
                <button
                  type="button"
                  onClick={() => {
                    setMobileOpen(false);
                    setAuthOpen(true);
                  }}
                  className="w-full text-left px-3 py-2 text-sm font-medium text-slate-700 hover:bg-slate-100 rounded-md flex items-center gap-2"
                >
                  <User className="w-4 h-4 text-slate-500" />
                  Sign In / Register
                </button>
              )}
              <div className="pt-2">
                <Link to="/analyze" className="btn-primary w-full text-sm">
                  Run Screening
                </Link>
              </div>
            </div>
          </div>
        )}
      </header>

      <AuthModal
        isOpen={authOpen}
        onClose={() => setAuthOpen(false)}
        onAuthSuccess={(u) => setUser(u)}
      />
      <HistoryDrawer
        isOpen={historyOpen}
        onClose={() => setHistoryOpen(false)}
        onSelectAnalysis={(rec) => {
          navigate(
            `/analyze?drug=${encodeURIComponent(rec.drug || rec.drug_name)}&food=${encodeURIComponent(rec.food || rec.food_name)}`
          );
        }}
      />
    </>
  );
}
