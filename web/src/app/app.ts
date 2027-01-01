import { ChangeDetectorRef, Component, inject } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ApiService } from './api.service';
import { AskResponse, DocumentItem } from './api.types';

type Notice = { kind: 'error' | 'success' | 'info'; text: string } | null;
type ChatEntry = { question: string; answer: string; sources: AskResponse['sources'] };

@Component({
  selector: 'app-root',
  imports: [FormsModule],
  styleUrl: './app.css',
  templateUrl: './app.html',
})
export class App {
  private readonly api = inject(ApiService);
  private readonly cdr = inject(ChangeDetectorRef);

  projects: string[] = [];
  selectedProject = '';
  newProjectName = '';
  newProjectOverview = 'A helpful assistant that answers questions about the uploaded documents.';
  overviewDraft = '';
  documents: DocumentItem[] = [];
  question = '';
  history: string[] = [];
  chat: ChatEntry[] = [];

  loadingProjects = false;
  loadingProject = false;
  creatingProject = false;
  savingOverview = false;
  loadingDocs = false;
  uploading = false;
  deletingDoc = '';
  asking = false;
  waitingFirstToken = false;

  notice: Notice = null;
  projectNotice: Notice = null;
  overviewNotice: Notice = null;
  docsNotice: Notice = null;
  chatNotice: Notice = null;

  constructor() {
    this.loadProjects();
  }

  private err(error: unknown, fallback: string): string {
    if (typeof error === 'object' && error !== null) {
      const e = error as { error?: { detail?: string } | string; message?: string };
      if (typeof e.error === 'string' && e.error) return e.error;
      if (typeof e.error === 'object' && e.error?.detail) return e.error.detail;
      if (e.message) return e.message;
    }
    return fallback;
  }

  loadProjects(select?: string): void {
    this.loadingProjects = true;
    this.projectNotice = null;
    this.api.listProjects().subscribe({
      next: (projects) => {
        this.cdr.markForCheck();
        this.projects = projects;
        this.loadingProjects = false;
        const target = select ?? this.selectedProject;
        if (target && projects.includes(target)) {
          if (target !== this.selectedProject) {
            this.selectProject(target);
          } else {
            this.refreshProject();
          }
        } else if (projects.length > 0) {
          this.selectProject(projects[0]);
        } else {
          this.selectedProject = '';
          this.overviewDraft = '';
          this.documents = [];
          this.chat = [];
          this.history = [];
        }
      },
      error: (error: unknown) => {
        this.cdr.markForCheck();
        this.loadingProjects = false;
        this.projectNotice = { kind: 'error', text: this.err(error, 'Could not load projects.') };
      },
    });
  }

  selectProject(name: string): void {
    if (!name) return;
    this.selectedProject = name;
    this.chat = [];
    this.history = [];
    this.question = '';
    this.chatNotice = null;
    this.refreshProject();
  }

  onProjectChange(value: string): void {
    this.selectProject(value);
  }

  refreshProject(): void {
    if (!this.selectedProject) return;
    this.loadingProject = true;
    this.overviewNotice = null;
    this.api.getProject(this.selectedProject).subscribe({
      next: (project) => {
        this.cdr.markForCheck();
        this.overviewDraft = project.overview;
        this.loadingProject = false;
      },
      error: (error: unknown) => {
        this.cdr.markForCheck();
        this.loadingProject = false;
        this.overviewNotice = { kind: 'error', text: this.err(error, 'Could not load project.') };
      },
    });
    this.loadDocuments();
  }

  createProject(): void {
    const name = this.newProjectName.trim();
    const overview = this.newProjectOverview.trim();
    if (!name) {
      this.projectNotice = { kind: 'error', text: 'Project name is required.' };
      return;
    }
    if (!/^[A-Za-z0-9_-]+$/.test(name)) {
      this.projectNotice = { kind: 'error', text: 'Name may contain only letters, digits, "-" and "_".' };
      return;
    }
    if (!overview) {
      this.projectNotice = { kind: 'error', text: 'Overview is required.' };
      return;
    }
    this.creatingProject = true;
    this.projectNotice = null;
    this.api.createProject(name, overview).subscribe({
      next: (project) => {
        this.cdr.markForCheck();
        this.creatingProject = false;
        this.newProjectName = '';
        this.newProjectOverview = 'A helpful assistant that answers questions about the uploaded documents.';
        this.projectNotice = { kind: 'success', text: `Project "${project.name}" created.` };
        this.loadProjects(project.name);
      },
      error: (error: unknown) => {
        this.cdr.markForCheck();
        this.creatingProject = false;
        this.projectNotice = { kind: 'error', text: this.err(error, 'Could not create project.') };
      },
    });
  }

  saveOverview(): void {
    if (!this.selectedProject) return;
    const overview = this.overviewDraft.trim();
    if (!overview) {
      this.overviewNotice = { kind: 'error', text: 'Overview cannot be empty.' };
      return;
    }
    this.savingOverview = true;
    this.overviewNotice = null;
    this.api.updateProject(this.selectedProject, overview).subscribe({
      next: (project) => {
        this.cdr.markForCheck();
        this.savingOverview = false;
        this.overviewDraft = project.overview;
        this.overviewNotice = { kind: 'success', text: 'Overview saved.' };
      },
      error: (error: unknown) => {
        this.cdr.markForCheck();
        this.savingOverview = false;
        this.overviewNotice = { kind: 'error', text: this.err(error, 'Could not save overview.') };
      },
    });
  }

  loadDocuments(): void {
    if (!this.selectedProject) {
      this.documents = [];
      return;
    }
    this.loadingDocs = true;
    this.docsNotice = null;
    this.api.listDocuments(this.selectedProject).subscribe({
      next: (docs) => {
        this.cdr.markForCheck();
        this.documents = docs;
        this.loadingDocs = false;
      },
      error: (error: unknown) => {
        this.cdr.markForCheck();
        this.loadingDocs = false;
        this.docsNotice = { kind: 'error', text: this.err(error, 'Could not load documents.') };
      },
    });
  }

  onFileSelected(event: Event): void {
    const input = event.target as HTMLInputElement;
    const file = input.files?.[0];
    if (!file || !this.selectedProject) return;
    this.uploading = true;
    this.docsNotice = { kind: 'info', text: `Uploading ${file.name}...` };
    this.api.uploadDocument(this.selectedProject, file).subscribe({
      next: (report) => {
        this.cdr.markForCheck();
        this.uploading = false;
        input.value = '';
        if (report.failed.length > 0) {
          this.docsNotice = { kind: 'error', text: report.failed.join('; ') };
        } else if (report.added.length > 0) {
          this.docsNotice = { kind: 'success', text: `Ingested: ${report.added.join(', ')}.` };
        } else if (report.skipped.length > 0) {
          this.docsNotice = { kind: 'info', text: `No changes (already up to date): ${report.skipped.join(', ')}.` };
        } else {
          this.docsNotice = { kind: 'info', text: 'Upload complete.' };
        }
        this.loadDocuments();
      },
      error: (error: unknown) => {
        this.cdr.markForCheck();
        this.uploading = false;
        input.value = '';
        this.docsNotice = { kind: 'error', text: this.err(error, 'Upload failed.') };
      },
    });
  }

  deleteDocument(doc: DocumentItem): void {
    if (!this.selectedProject || this.deletingDoc) return;
    if (!confirm(`Delete "${doc.name}"? This also removes its indexed chunks.`)) return;
    this.deletingDoc = doc.name;
    this.docsNotice = null;
    this.api.deleteDocument(this.selectedProject, doc.name).subscribe({
      next: (result) => {
        this.cdr.markForCheck();
        this.deletingDoc = '';
        this.docsNotice = {
          kind: 'success',
          text: `Deleted ${result.source} (chunks removed: ${result.removed_chunks}).`,
        };
        this.loadDocuments();
      },
      error: (error: unknown) => {
        this.cdr.markForCheck();
        this.deletingDoc = '';
        this.docsNotice = { kind: 'error', text: this.err(error, 'Could not delete document.') };
      },
    });
  }

  async ask(): Promise<void> {
    if (!this.selectedProject) return;
    const question = this.question.trim();
    if (question.length < 2) {
      this.chatNotice = { kind: 'error', text: 'Please enter a question (at least 2 characters).' };
      return;
    }
    this.asking = true;
    this.waitingFirstToken = true;
    this.chatNotice = null;

    const entry: ChatEntry = { question, answer: '', sources: [] };
    this.chat.unshift(entry);
    this.question = '';
    this.cdr.detectChanges();

    const history = [...this.history];
    try {
      const res = await fetch(`/projects/${encodeURIComponent(this.selectedProject)}/ask/stream`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ question, history }),
      });
      if (!res.ok || !res.body) {
        let detail = `Request failed (${res.status})`;
        try {
          const data = await res.json();
          detail = (data && (data.detail || data.message)) || detail;
        } catch { /* ignore */ }
        throw new Error(detail);
      }

      const reader = res.body.getReader();
      const decoder = new TextDecoder();
      let buffer = '';
      let gotDone = false;

      while (true) {
        const { value, done } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        const frames = buffer.split('\n\n');
        buffer = frames.pop() ?? '';
        for (const frame of frames) {
          const lines = frame.split('\n').filter((l) => l.startsWith('data:'));
          if (lines.length === 0) continue;
          const data = lines.map((l) => l.slice(5).trimStart()).join('\n');
          if (!data) continue;
          let evt: any;
          try {
            evt = JSON.parse(data);
          } catch {
            continue;
          }
          if (evt.type === 'token') {
            if (this.waitingFirstToken) this.waitingFirstToken = false;
            entry.answer += evt.text ?? '';
            this.cdr.detectChanges();
          } else if (evt.type === 'done') {
            entry.sources = evt.sources ?? [];
            this.history.push(question);
            gotDone = true;
            this.cdr.detectChanges();
          } else if (evt.type === 'error') {
            throw new Error(evt.message || 'Streaming error.');
          }
        }
      }

      if (!gotDone && !entry.answer) {
        throw new Error('No answer received.');
      }
      if (!gotDone) {
        // stream ended without explicit done event
        this.history.push(question);
      }
    } catch (error: unknown) {
      const message = this.err(error, 'Could not get an answer.');
      if (!entry.answer) {
        entry.answer = `Error: ${message}`;
      } else {
        entry.answer += `\n\n[Error: ${message}]`;
      }
      this.chatNotice = { kind: 'error', text: message };
      this.cdr.detectChanges();
    } finally {
      this.asking = false;
      this.waitingFirstToken = false;
      this.cdr.detectChanges();
    }
  }

  clearChat(): void {
    this.chat = [];
    this.history = [];
    this.chatNotice = null;
  }

  formatSize(bytes: number): string {
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  }
}
