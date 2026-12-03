import { useState, useEffect } from 'react';
import { Link, useLocation } from 'react-router-dom';
import {
  Activity,
  BookOpen,
  FileSpreadsheet,
  History,
  Menu,
  X,
  User,
  LogOut,
  ExternalLink,
  ShieldCheck,
} from 'lucide-react';
import AuthModal from '../AuthModal';
import { authService } from '../../services/api';
import { API_BASE_URL } from '../../utils/constants';

interface AppShellProps {
  children: React.ReactNode;
}

const navItems = [
  { label: 'Screening Studio', path: '/', matchPaths: ['/', '/analyze'], icon: Activity },
  { label: 'Compound Explorer', path: '/explorer', matchPaths: ['/explorer'], icon: BookOpen },
  { label: 'Batch Screener', path: '/batch', matchPaths: ['/batch'], icon: FileSpreadsheet },
  { label: 'Audit History', path: '/history', matchPaths: ['/history'], icon: History },
];

export default function AppShell({ children }: AppShellProps) {
  const location = useLocation();
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [authOpen, setAuthOpen] = useState(false);
  const [user, setUser] = useState<any>(authService.getCurrentUser());

  useEffect(() => {
    setMobileMenuOpen(false);
  }, [location.pathname]);

  const handleLogout = () => {
    authService.logout();
    setUser(null);
  };

  const isNavActive = (matchPaths: string[]) => {
    if (matchPaths.includes('/')) {
      return location.pathname === '/' || location.pathname === '/analyze';
    }
    return matchPaths.some((p) => location.pathname.startsWith(p));
  };

  const SidebarContent = () => (
    <div className="flex flex-col h-full bg-gray-900 text-gray-200 select-none">
      {/* Brand Header */}
      <div className="px-5 py-5 border-b border-gray-800">
        <Link to="/" className="flex items-center gap-3">
          <div className="w-8 h-8 rounded-lg bg-teal-600 flex items-center justify-center text-white font-display font-bold text-sm tracking-tight">
            MP
          </div>
          <div>
            <span className="font-display text-sm font-bold text-white tracking-tight block">
              MedPair Studio
            </span>
            <span className="text-[11px] text-gray-400 block">
              Drug–Food Pharmacology
            </span>
          </div>
        </Link>
      </div>

      {/* Navigation Links */}
      <nav aria-label="Workspace navigation" className="flex-1 px-3 py-4 space-y-1">
        <p className="px-3 pb-2 text-[10px] font-semibold uppercase tracking-wider text-gray-500">
          Workspace
        </p>
        {navItems.map((item) => {
          const Icon = item.icon;
          const active = isNavActive(item.matchPaths);
          return (
            <Link
              key={item.path}
              to={item.path}
              className={`flex items-center gap-2.5 px-3 py-2.5 rounded-lg text-sm font-medium transition-colors ${
                active
                  ? 'bg-teal-600/20 text-teal-300 border border-teal-500/30'
                  : 'text-gray-300 hover:bg-gray-800 hover:text-white border border-transparent'
              }`}
            >
              <Icon className={`w-4 h-4 flex-shrink-0 ${active ? 'text-teal-400' : 'text-gray-400'}`} />
              <span>{item.label}</span>
            </Link>
          );
        })}

        <div className="pt-5">
          <p className="px-3 pb-2 text-[10px] font-semibold uppercase tracking-wider text-gray-500">
            Reference
          </p>
          <a
            href={`${API_BASE_URL}/docs`}
            target="_blank"
            rel="noreferrer"
            className="flex items-center justify-between px-3 py-2 rounded-lg text-xs font-medium text-gray-400 hover:bg-gray-800 hover:text-gray-200 transition-colors"
          >
            <span>OpenAPI Docs</span>
            <ExternalLink className="w-3.5 h-3.5" />
          </a>
        </div>
      </nav>

      {/* Bottom User & Research Notice */}
      <div className="p-3 border-t border-gray-800 space-y-2.5">
        {user ? (
          <div className="flex items-center justify-between gap-2 px-3 py-2 rounded-lg bg-gray-800/80 border border-gray-700">
            <div className="flex items-center gap-2 min-w-0">
              <User className="w-4 h-4 text-teal-400 flex-shrink-0" />
              <span className="text-xs font-medium text-gray-200 truncate">
                {user.full_name || user.email.split('@')[0]}
              </span>
            </div>
            <button
              type="button"
              onClick={handleLogout}
              title="Sign Out"
              aria-label="Sign Out"
              className="p-1 text-gray-400 hover:text-rose-400 rounded transition-colors"
            >
              <LogOut className="w-3.5 h-3.5" />
            </button>
          </div>
        ) : (
          <button
            type="button"
            onClick={() => setAuthOpen(true)}
            className="w-full flex items-center gap-2 px-3 py-2 rounded-lg text-xs font-medium bg-gray-800 text-gray-200 hover:bg-gray-700 border border-gray-700 transition-colors"
          >
            <User className="w-3.5 h-3.5 text-teal-400" />
            <span>Researcher Sign In</span>
          </button>
        )}

        <div className="px-3 py-2 rounded-lg bg-gray-800/40 border border-gray-800 flex items-start gap-2">
          <ShieldCheck className="w-3.5 h-3.5 text-gray-400 flex-shrink-0 mt-0.5" />
          <p className="text-[11px] text-gray-400 leading-snug">
            Research &amp; educational reference only. Not clinical medical advice.
          </p>
        </div>
      </div>
    </div>
  );

  return (
    <>
      <div className="min-h-dvh flex flex-col lg:flex-row bg-canvas text-zinc-900">
        {/* Desktop Persistent Sidebar */}
        <aside className="hidden lg:block lg:w-64 lg:flex-shrink-0 lg:sticky lg:top-0 lg:h-dvh print:hidden">
          <SidebarContent />
        </aside>

        {/* Mobile Header */}
        <header className="lg:hidden sticky top-0 z-40 bg-gray-900 text-white border-b border-gray-800 px-4 h-14 flex items-center justify-between print:hidden">
          <Link to="/" className="flex items-center gap-2.5">
            <div className="w-7 h-7 rounded-md bg-teal-600 flex items-center justify-center text-white font-display font-bold text-xs">
              MP
            </div>
            <span className="font-display text-sm font-bold tracking-tight">MedPair Studio</span>
          </Link>
          <button
            type="button"
            onClick={() => setMobileMenuOpen(!mobileMenuOpen)}
            aria-label={mobileMenuOpen ? 'Close navigation menu' : 'Open navigation menu'}
            className="p-2 rounded-md text-gray-300 hover:text-white hover:bg-gray-800"
          >
            {mobileMenuOpen ? <X className="w-5 h-5" /> : <Menu className="w-5 h-5" />}
          </button>
        </header>

        {/* Mobile Slide Drawer */}
        {mobileMenuOpen && (
          <div className="lg:hidden fixed inset-0 z-50 flex print:hidden">
            <div className="w-64 h-full">
              <SidebarContent />
            </div>
            <div
              className="flex-1 bg-black/50"
              onClick={() => setMobileMenuOpen(false)}
            />
          </div>
        )}

        {/* Main Workspace Canvas */}
        <main className="flex-1 min-w-0">
          {children}
        </main>
      </div>

      <AuthModal
        isOpen={authOpen}
        onClose={() => setAuthOpen(false)}
        onAuthSuccess={(u) => setUser(u)}
      />
    </>
  );
}
