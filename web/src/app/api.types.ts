export interface ProjectSummary {
  name: string;
  overview: string;
}

export interface DocumentItem {
  name: string;
  size: number;
  supported: boolean;
}

export interface SourceItem {
  n: number;
  source: string;
  page: number | null;
  content: string;
  score: number;
}

export interface AskResponse {
  answer: string;
  sources: SourceItem[];
}

export interface IngestReport {
  added: string[];
  skipped: string[];
  removed: string[];
  failed: string[];
}
