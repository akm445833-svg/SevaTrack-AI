import { ChevronLeft, ChevronRight } from "lucide-react";
import { formatNumber } from "@/utils/format";

interface PaginationProps {
  page: number;
  pages: number;
  total?: number;
  onPageChange: (page: number) => void;
}

export function Pagination({ page, pages, total, onPageChange }: PaginationProps) {
  if (pages <= 1) {
    return total !== undefined ? (
      <p className="text-sm text-slate-500">{formatNumber(total)} results</p>
    ) : null;
  }

  const start = Math.max(1, Math.min(page - 2, pages - 4));
  const windowPages = Array.from({ length: Math.min(5, pages) }, (_, index) => start + index).filter(
    (value) => value >= 1 && value <= pages,
  );

  return (
    <div className="flex flex-wrap items-center justify-between gap-3">
      <p className="text-sm text-slate-500">
        Page {page} of {pages}
        {total !== undefined ? ` · ${formatNumber(total)} results` : ""}
      </p>
      <div className="flex items-center gap-1">
        <button
          type="button"
          className="btn-secondary px-2.5 py-2"
          onClick={() => onPageChange(page - 1)}
          disabled={page <= 1}
          aria-label="Previous page"
        >
          <ChevronLeft className="h-4 w-4" aria-hidden="true" />
        </button>
        {windowPages.map((value) => (
          <button
            key={value}
            type="button"
            onClick={() => onPageChange(value)}
            className={
              value === page
                ? "btn bg-brand-700 px-3.5 py-2 text-white"
                : "btn-ghost px-3.5 py-2"
            }
            aria-current={value === page ? "page" : undefined}
          >
            {value}
          </button>
        ))}
        <button
          type="button"
          className="btn-secondary px-2.5 py-2"
          onClick={() => onPageChange(page + 1)}
          disabled={page >= pages}
          aria-label="Next page"
        >
          <ChevronRight className="h-4 w-4" aria-hidden="true" />
        </button>
      </div>
    </div>
  );
}
