import type { PolicyData } from '../../types';
import { Card } from '../ui/Card';

interface PolicyCardProps {
  data: PolicyData;
}

export function PolicyCard({ data }: PolicyCardProps) {
  return (
    <Card>
      {data.sections.map((section) => (
        <section key={section.section_id}>
          <div className="px-4 py-3.5">
            <p className="text-sm text-ink leading-relaxed whitespace-pre-wrap">
              {section.content}
            </p>
          </div>
          <div className="px-4 py-2.5 bg-subtle/60 border-t border-border text-xs text-muted">
            Source: Acme Leave Policy · {section.title} · v{section.version}
          </div>
        </section>
      ))}
    </Card>
  );
}
