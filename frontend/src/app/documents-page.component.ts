import { CommonModule } from '@angular/common';
import { Component, OnDestroy, OnInit, inject } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { ApiService, DocumentRecord } from './api.service';

@Component({
  selector: 'app-documents-page',
  standalone: true,
  imports: [CommonModule, FormsModule, RouterLink],
  template: `
    <section class="card">
      <h2 style="margin-top: 0;">Upload Invoice</h2>
      <form (ngSubmit)="upload()" class="upload-row">
        <input
          type="file"
          accept=".pdf,image/*"
          (change)="onFileSelected($event)"
          required
        />
        <select [(ngModel)]="method" name="method" aria-label="Extraction method">
          <option value="ocr">OCR + LLM</option>
          <option value="vision">Vision LLM</option>
        </select>
        <button type="submit" class="btn-primary" [disabled]="!selectedFile || uploading">
          {{ uploading ? 'Uploading...' : 'Upload' }}
        </button>
      </form>
      <p *ngIf="error" class="error-text" style="margin-bottom: 0;">{{ error }}</p>
    </section>

    <section class="card">
      <div class="header-row">
        <h2 style="margin: 0;">Documents</h2>
        <button type="button" (click)="load()">Refresh</button>
      </div>

      <p *ngIf="loading" class="muted">Loading documents...</p>
      <p *ngIf="!loading && documents.length === 0" class="muted">No documents uploaded yet.</p>

      <table *ngIf="documents.length > 0">
        <thead>
          <tr>
            <th>File</th>
            <th>Method</th>
            <th>Status</th>
            <th>Created</th>
            <th></th>
          </tr>
        </thead>
        <tbody>
          <tr *ngFor="let doc of documents">
            <td>{{ doc.filename }}</td>
            <td>{{ doc.method }}</td>
            <td><span class="badge" [ngClass]="'badge-' + doc.status">{{ doc.status }}</span></td>
            <td class="muted">{{ doc.createdAt ? (doc.createdAt | date: 'short') : '-' }}</td>
            <td style="text-align: right;">
              <a [routerLink]="['/documents', doc.id]">Review</a>
            </td>
          </tr>
        </tbody>
      </table>
    </section>
  `,
  styles: [
    `
      .upload-row {
        display: flex;
        flex-wrap: wrap;
        gap: 0.75rem;
        align-items: center;
      }
      .header-row {
        display: flex;
        justify-content: space-between;
        align-items: center;
        margin-bottom: 0.75rem;
      }
    `,
  ],
})
export class DocumentsPageComponent implements OnInit, OnDestroy {
  private readonly api = inject(ApiService);
  private pollTimer: ReturnType<typeof setInterval> | null = null;

  documents: DocumentRecord[] = [];
  selectedFile: File | null = null;
  method: 'ocr' | 'vision' = 'ocr';
  loading = false;
  uploading = false;
  error = '';

  ngOnInit(): void {
    this.load();
    this.pollTimer = setInterval(() => {
      if (this.documents.some((d) => d.status === 'PENDING' || d.status === 'PROCESSING')) {
        this.load(false);
      }
    }, 3000);
  }

  ngOnDestroy(): void {
    if (this.pollTimer) {
      clearInterval(this.pollTimer);
    }
  }

  onFileSelected(event: Event): void {
    const input = event.target as HTMLInputElement;
    this.selectedFile = input.files?.[0] ?? null;
  }

  load(showSpinner = true): void {
    if (showSpinner) {
      this.loading = true;
    }
    this.error = '';
    this.api.listDocuments().subscribe({
      next: (docs) => {
        this.documents = docs;
        this.loading = false;
      },
      error: (err) => {
        this.error = err?.error?.message || 'Failed to load documents.';
        this.loading = false;
      },
    });
  }

  upload(): void {
    if (!this.selectedFile) {
      return;
    }
    this.uploading = true;
    this.error = '';
    this.api.uploadDocument(this.selectedFile, this.method).subscribe({
      next: () => {
        this.selectedFile = null;
        this.uploading = false;
        this.load();
      },
      error: (err) => {
        this.error = err?.error?.message || 'Upload failed.';
        this.uploading = false;
      },
    });
  }
}
