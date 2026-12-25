import { CommonModule } from '@angular/common';
import { Component, OnInit, inject } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { DomSanitizer, SafeResourceUrl } from '@angular/platform-browser';
import { ActivatedRoute, RouterLink } from '@angular/router';
import {
  ApiService,
  ChatCitation,
  DocumentRecord,
  FieldValue,
  INVOICE_FIELDS,
  ValidationIssue,
} from './api.service';

interface ChatMessage {
  role: 'user' | 'assistant';
  text: string;
  citations?: ChatCitation[];
}

@Component({
  selector: 'app-review-page',
  standalone: true,
  imports: [CommonModule, FormsModule, RouterLink],
  template: `
    <div style="margin-bottom: 0.75rem;">
      <a routerLink="/">&larr; Back to documents</a>
    </div>

    <p *ngIf="loading" class="muted">Loading document...</p>
    <p *ngIf="error" class="error-text">{{ error }}</p>

    <ng-container *ngIf="doc">
      <div class="review-header card">
        <div>
          <h2 style="margin: 0 0 0.25rem 0;">{{ doc.filename }}</h2>
          <span class="badge" [ngClass]="'badge-' + doc.status">{{ doc.status }}</span>
          <span class="muted" style="margin-left: 0.6rem;">Method: {{ doc.method }}</span>
        </div>
        <div class="action-row">
          <button type="button" (click)="saveFields()" [disabled]="saving">
            {{ saving ? 'Saving...' : 'Save Fields' }}
          </button>
          <button type="button" class="btn-approve" (click)="setDecision('approve')" [disabled]="acting">
            Approve
          </button>
          <button type="button" class="btn-reject" (click)="setDecision('reject')" [disabled]="acting">
            Reject
          </button>
        </div>
      </div>

      <div *ngIf="doc.errorMessage" class="warning-box">
        <strong>Error:</strong> {{ doc.errorMessage }}
      </div>

      <div *ngIf="issues.length > 0" class="warning-box">
        <strong>Warnings:</strong>
        <ul style="margin: 0.35rem 0 0 1.2rem; padding: 0;">
          <li *ngFor="let issue of issues">{{ issue.message }}</li>
        </ul>
      </div>

      <div class="split-layout">
        <section class="card preview-pane">
          <h3 style="margin-top: 0;">Document</h3>
          <img
            *ngIf="isImage; else pdfView"
            [src]="fileUrl"
            [alt]="doc.filename"
            class="doc-image"
          />
          <ng-template #pdfView>
            <iframe [src]="safeFileUrl" class="doc-frame" title="Document preview"></iframe>
          </ng-template>
        </section>

        <div class="side-pane">
          <section class="card">
            <h3 style="margin-top: 0;">Extracted Fields</h3>
            <div class="field-grid">
              <div *ngFor="let key of fieldKeys" class="field-row">
                <label [for]="'field-' + key">
                  {{ formatLabel(key) }}
                  <span *ngIf="fields[key]?.page" class="muted">(p. {{ fields[key].page }})</span>
                </label>
                <input
                  [id]="'field-' + key"
                  type="text"
                  [ngModel]="fields[key]?.value ?? ''"
                  (ngModelChange)="onFieldChange(key, $event)"
                />
              </div>
            </div>
            <p *ngIf="saveMessage" class="muted" style="margin-bottom: 0;">{{ saveMessage }}</p>
          </section>

          <section class="card">
            <h3 style="margin-top: 0;">Chat</h3>
            <div class="chat-log">
              <p *ngIf="messages.length === 0" class="muted" style="margin: 0;">
                Ask a question about this document.
              </p>
              <div *ngFor="let msg of messages" class="chat-msg" [ngClass]="'msg-' + msg.role">
                <div><strong>{{ msg.role === 'user' ? 'You' : 'DocuMind' }}:</strong> {{ msg.text }}</div>
                <div *ngIf="msg.citations && msg.citations.length > 0" class="citations muted">
                  Pages:
                  <span *ngFor="let c of msg.citations; let last = last">
                    p. {{ c.page }}{{ last ? '' : ', ' }}
                  </span>
                </div>
              </div>
            </div>
            <form (ngSubmit)="sendChat()" class="chat-form">
              <input
                type="text"
                [(ngModel)]="question"
                name="question"
                placeholder="Ask about this invoice..."
                style="flex: 1;"
              />
              <button type="submit" class="btn-primary" [disabled]="chatting || !question.trim()">
                {{ chatting ? '...' : 'Send' }}
              </button>
            </form>
          </section>
        </div>
      </div>
    </ng-container>
  `,
  styles: [
    `
      .review-header {
        display: flex;
        flex-wrap: wrap;
        justify-content: space-between;
        align-items: center;
        gap: 0.75rem;
      }
      .action-row {
        display: flex;
        gap: 0.5rem;
      }
      .split-layout {
        display: grid;
        grid-template-columns: 1.15fr 0.85fr;
        gap: 1rem;
        align-items: start;
      }
      .doc-frame {
        width: 100%;
        height: 760px;
        border: 1px solid var(--border);
        border-radius: 6px;
        background: #fff;
      }
      .doc-image {
        max-width: 100%;
        border: 1px solid var(--border);
        border-radius: 6px;
      }
      .field-grid {
        display: grid;
        gap: 0.6rem;
      }
      .field-row {
        display: grid;
        gap: 0.2rem;
      }
      .field-row label {
        font-size: 0.85rem;
        font-weight: 600;
      }
      .chat-log {
        max-height: 280px;
        overflow-y: auto;
        border: 1px solid var(--border);
        border-radius: 6px;
        padding: 0.65rem;
        margin-bottom: 0.65rem;
        background: #fafbfc;
      }
      .chat-msg {
        margin-bottom: 0.6rem;
        font-size: 0.9rem;
      }
      .chat-msg:last-child {
        margin-bottom: 0;
      }
      .chat-form {
        display: flex;
        gap: 0.5rem;
      }
      .citations {
        margin-top: 0.15rem;
      }
      @media (max-width: 900px) {
        .split-layout {
          grid-template-columns: 1fr;
        }
        .doc-frame {
          height: 460px;
        }
      }
    `,
  ],
})
export class ReviewPageComponent implements OnInit {
  private readonly route = inject(ActivatedRoute);
  private readonly api = inject(ApiService);
  private readonly sanitizer = inject(DomSanitizer);

  readonly fieldKeys = [...INVOICE_FIELDS];

  docId = '';
  doc: DocumentRecord | null = null;
  fields: Record<string, FieldValue> = {};
  issues: ValidationIssue[] = [];
  fileUrl = '';
  safeFileUrl: SafeResourceUrl = '';
  isImage = false;

  loading = false;
  saving = false;
  acting = false;
  chatting = false;
  error = '';
  saveMessage = '';

  question = '';
  messages: ChatMessage[] = [];

  ngOnInit(): void {
    this.docId = this.route.snapshot.paramMap.get('id') || '';
    if (!this.docId) {
      this.error = 'Missing document ID.';
      return;
    }
    this.fileUrl = this.api.getFileUrl(this.docId);
    this.safeFileUrl = this.sanitizer.bypassSecurityTrustResourceUrl(this.fileUrl);
    this.loadDocument();
  }

  private loadDocument(): void {
    this.loading = true;
    this.error = '';
    this.api.getDocument(this.docId).subscribe({
      next: (doc) => {
        this.applyDocument(doc);
        this.loading = false;
      },
      error: (err) => {
        this.error = err?.error?.message || 'Failed to load document.';
        this.loading = false;
      },
    });
  }

  private applyDocument(doc: DocumentRecord): void {
    this.doc = doc;
    const type = (doc.contentType || '').toLowerCase();
    const name = (doc.filename || '').toLowerCase();
    this.isImage = type.startsWith('image/') || /\.(png|jpe?g|webp|bmp|tiff?)$/.test(name);

    let parsedFields: Record<string, FieldValue> = {};
    if (doc.fields) {
      parsedFields = doc.fields;
    } else if (doc.fieldsJson) {
      try {
        parsedFields = JSON.parse(doc.fieldsJson);
      } catch {
        parsedFields = {};
      }
    }

    const normalized: Record<string, FieldValue> = {};
    for (const key of this.fieldKeys) {
      const entry = parsedFields[key];
      normalized[key] = entry ? { value: entry.value ?? null, page: entry.page ?? null } : { value: null, page: null };
    }
    this.fields = normalized;

    if (doc.issues) {
      this.issues = doc.issues;
    } else if (doc.issuesJson) {
      try {
        this.issues = JSON.parse(doc.issuesJson);
      } catch {
        this.issues = [];
      }
    } else {
      this.issues = [];
    }
  }

  formatLabel(key: string): string {
    return key.replace(/_/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase());
  }

  onFieldChange(key: string, value: string): void {
    this.fields[key] = {
      value: value === '' ? null : value,
      page: this.fields[key]?.page ?? null,
    };
  }

  saveFields(): void {
    this.saving = true;
    this.saveMessage = '';
    this.error = '';
    this.api.updateFields(this.docId, this.fields).subscribe({
      next: (doc) => {
        this.applyDocument(doc);
        this.saveMessage = 'Fields saved.';
        this.saving = false;
      },
      error: (err) => {
        this.error = err?.error?.message || 'Failed to save fields.';
        this.saving = false;
      },
    });
  }

  setDecision(decision: 'approve' | 'reject'): void {
    this.acting = true;
    this.error = '';
    const call = decision === 'approve' ? this.api.approve(this.docId) : this.api.reject(this.docId);
    call.subscribe({
      next: (doc) => {
        this.applyDocument(doc);
        this.acting = false;
      },
      error: (err) => {
        this.error = err?.error?.message || `Failed to ${decision} document.`;
        this.acting = false;
      },
    });
  }

  sendChat(): void {
    const q = this.question.trim();
    if (!q) {
      return;
    }
    this.messages.push({ role: 'user', text: q });
    this.question = '';
    this.chatting = true;
    this.api.chat(this.docId, q).subscribe({
      next: (res) => {
        this.messages.push({ role: 'assistant', text: res.answer, citations: res.citations });
        this.chatting = false;
      },
      error: (err) => {
        this.messages.push({
          role: 'assistant',
          text: err?.error?.message || 'Chat request failed.',
        });
        this.chatting = false;
      },
    });
  }
}
