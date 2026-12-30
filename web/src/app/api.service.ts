import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';
import { AskResponse, DocumentItem, IngestReport, ProjectSummary } from './api.types';

@Injectable({ providedIn: 'root' })
export class ApiService {
  private readonly http = inject(HttpClient);

  listProjects(): Observable<string[]> {
    return this.http.get<string[]>('/projects');
  }

  getProject(name: string): Observable<ProjectSummary> {
    return this.http.get<ProjectSummary>(`/projects/${encodeURIComponent(name)}`);
  }

  createProject(name: string, overview: string): Observable<ProjectSummary> {
    return this.http.post<ProjectSummary>('/projects', { name, overview });
  }

  updateProject(name: string, overview: string): Observable<ProjectSummary> {
    return this.http.put<ProjectSummary>(`/projects/${encodeURIComponent(name)}`, { overview });
  }

  listDocuments(name: string): Observable<DocumentItem[]> {
    return this.http.get<DocumentItem[]>(`/projects/${encodeURIComponent(name)}/documents`);
  }

  uploadDocument(name: string, file: File): Observable<IngestReport> {
    const data = new FormData();
    data.append('file', file);
    return this.http.post<IngestReport>(`/projects/${encodeURIComponent(name)}/documents`, data);
  }

  deleteDocument(name: string, filename: string): Observable<{ source: string; removed_file: boolean; removed_chunks: number }> {
    return this.http.delete<{ source: string; removed_file: boolean; removed_chunks: number }>(
      `/projects/${encodeURIComponent(name)}/documents/${encodeURIComponent(filename)}`,
    );
  }

  ask(name: string, question: string, history: string[]): Observable<AskResponse> {
    return this.http.post<AskResponse>(`/projects/${encodeURIComponent(name)}/ask`, { question, history });
  }
}
