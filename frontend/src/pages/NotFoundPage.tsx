import { Link } from "react-router-dom";
import { Compass, Home, MapPin } from "lucide-react";

export function NotFoundPage() {
  return (
    <div className="grid min-h-screen place-items-center bg-gradient-to-br from-slate-50 to-brand-50 px-4">
      <div className="card-pad max-w-lg text-center">
        <span className="mx-auto mb-4 inline-flex rounded-2xl bg-brand-700 p-3 text-white">
          <Compass className="h-8 w-8" aria-hidden="true" />
        </span>
        <p className="text-sm font-semibold uppercase tracking-widest text-brand-600">404</p>
        <h1 className="mt-1 text-2xl font-bold text-slate-900">This page is off the map</h1>
        <p className="mt-2 text-sm text-slate-600">
          The page you requested does not exist. Head back to the overview or explore facilities.
        </p>
        <div className="mt-6 flex flex-wrap justify-center gap-2">
          <Link to="/" className="btn-primary">
            <Home className="h-4 w-4" aria-hidden="true" />
            Back to overview
          </Link>
          <Link to="/facilities" className="btn-secondary">
            <MapPin className="h-4 w-4" aria-hidden="true" />
            Facility explorer
          </Link>
        </div>
      </div>
    </div>
  );
}
