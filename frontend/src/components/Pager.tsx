import { useState } from 'react';
import { ChevronLeft, ChevronRight } from 'lucide-react';

export function usePages(total: number, size: number, scope: string, initial = 0) {
  const [choice, pick] = useState({ scope, page: Math.floor(Math.max(0, initial) / size) });
  const last = Math.max(0, Math.ceil(total / size) - 1);
  const page = choice.scope === scope ? Math.min(choice.page, last) : Math.floor(Math.max(0, initial) / size);
  if (choice.scope !== scope || choice.page !== page) pick({ scope, page });
  const offset = page * size;
  const controls = last > 0 && (
    <div className="line pager">
      <button
        className="btn"
        title="Previous page"
        disabled={page === 0}
        onClick={() => pick({ scope, page: page - 1 })}
      >
        <ChevronLeft />
      </button>
      <small aria-live="polite">
        {offset + 1}–{Math.min(total, offset + size)} of {total}
      </small>
      <button
        className="btn"
        title="Next page"
        disabled={page === last}
        onClick={() => pick({ scope, page: page + 1 })}
      >
        <ChevronRight />
      </button>
    </div>
  );
  return {
    offset,
    controls,
    locate: (i: number) => pick({ scope, page: Math.floor(Math.max(0, i) / size) }),
  };
}
