import { FlaskConical } from 'lucide-react';
import { Link } from 'react-router-dom';
import { API_BASE_URL } from '../../utils/constants';

export default function Footer() {
  return (
    <footer className="border-t border-slate-200 bg-white print:hidden">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-12">
        <div className="grid grid-cols-1 md:grid-cols-4 gap-8 mb-10">
          <div>
            <div className="flex items-center gap-2.5 mb-3">
              <div className="w-7 h-7 rounded-md bg-blue-700 flex items-center justify-center text-white">
                <FlaskConical className="w-3.5 h-3.5" />
              </div>
              <span className="font-display text-sm font-bold text-slate-900">
                PharmacoFood
              </span>
            </div>
            <p className="text-xs text-slate-600 leading-relaxed max-w-xs">
              Computational screening for food and drug pharmacokinetic interactions, CYP450 clearance pathways, and molecular descriptors.
            </p>
          </div>

          <div>
            <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-900 mb-3">
              Workbench
            </h4>
            <ul className="space-y-2 text-xs text-slate-600">
              <li>
                <Link to="/" className="hover:text-blue-700 transition-colors">
                  Interaction Checker
                </Link>
              </li>
              <li>
                <Link to="/analyze" className="hover:text-blue-700 transition-colors">
                  Pairwise Screening
                </Link>
              </li>
              <li>
                <Link to="/history" className="hover:text-blue-700 transition-colors">
                  Analysis History
                </Link>
              </li>
            </ul>
          </div>

          <div>
            <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-900 mb-3">
              Methodology
            </h4>
            <ul className="space-y-2 text-xs text-slate-600">
              <li>
                <Link to="/#methodology" className="hover:text-blue-700 transition-colors">
                  RDKit Feature Pipeline
                </Link>
              </li>
              <li>
                <Link to="/#methodology" className="hover:text-blue-700 transition-colors">
                  CYP450 Isoenzyme Matrix
                </Link>
              </li>
              <li>
                <Link to="/#data-sources" className="hover:text-blue-700 transition-colors">
                  Data Provenance
                </Link>
              </li>
            </ul>
          </div>

          <div>
            <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-900 mb-3">
              Developer
            </h4>
            <ul className="space-y-2 text-xs text-slate-600">
              <li>
                <a
                  href={`${API_BASE_URL}/docs`}
                  target="_blank"
                  rel="noreferrer"
                  className="hover:text-blue-700 transition-colors"
                >
                  FastAPI Swagger Docs
                </a>
              </li>
              <li>
                <a
                  href={`${API_BASE_URL}/api/health`}
                  target="_blank"
                  rel="noreferrer"
                  className="hover:text-blue-700 transition-colors"
                >
                  API Health Status
                </a>
              </li>
            </ul>
          </div>
        </div>

        <div className="pt-6 border-t border-slate-200 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-3 text-xs text-slate-500">
          <p>
            PharmacoFood Interaction Reference · Research and educational use only.
          </p>
          <p>
            Not a substitute for clinical judgment or professional medical advice.
          </p>
        </div>
      </div>
    </footer>
  );
}
