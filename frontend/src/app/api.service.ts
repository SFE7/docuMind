import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';

export interface FieldValue {
  value: string | number | null;
  page: number | null;
}

export interface ValidationIssue {
  code: string;
  field: string;
  message: string;
}

export interface DocumentRecord {
  id: string;
  filename: string;
  contentType?: string | null;
  method: 'ocr' | 'vision' | string;
  status: string;
  errorMessage?: string | null;
  fieldsJson?: string | null;
  issuesJson?: string | null;
  fields?: Record<string, FieldValue> | null;
  issues?: ValidationIssue[] | null;
  createdAt?: string;
}

export interface ChatCitation {
  page: number;
  excerpt: string;
}

export interface ChatResponse {
  answer: string;
  citations: ChatCitation[];
}

export const INVOICE_FIELDS = [
  'invoice_number',
  'supplier',
  'client',
  'issue_date',
  'due_date',
  'subtotal',
  'tax',
  'total',
  'currency',
] as const;

@Injectable({ providedIn: 'root' })
export class ApiService {
  private readonly http = inject(HttpClient);
  private readonly baseUrl = '/api/documents';

  listDocuments(): Observable<DocumentRecord[]> {
    return this.http.get<DocumentRecord[]>(this.baseUrl);
  }

  getDocument(id: string): Observable<DocumentRecord> {
    return this.http.get<DocumentRecord>(`${this.baseUrl}/${id}`);
  }

  getFileUrl(id: string): string {
    return `${this.baseUrl}/${id}/file`;
  }

  uploadDocument(file: File, method: 'ocr' | 'vision'): Observable<DocumentRecord> {
    const formData = new FormData();
    formData.append('file', file);
    formData.append('method', method);
    return this.http.post<DocumentRecord>(this.baseUrl, formData);
  }

  updateFields(id: string, fields: Record<string, FieldValue>): Observable<DocumentRecord> {
    return this.http.put<DocumentRecord>(`${this.baseUrl}/${id}/fields`, fields);
  }

  approve(id: string): Observable<DocumentRecord> {
    return this.http.post<DocumentRecord>(`${this.baseUrl}/${id}/approve`, {});
  }

  reject(id: string): Observable<DocumentRecord> {
    return this.http.post<DocumentRecord>(`${this.baseUrl}/${id}/reject`, {});
  }

  chat(id: string, question: string): Observable<ChatResponse> {
    return this.http.post<ChatResponse>(`${this.baseUrl}/${id}/chat`, { question });
  }
}
