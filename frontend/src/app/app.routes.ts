import { Routes } from '@angular/router';
import { DocumentsPageComponent } from './documents-page.component';
import { ReviewPageComponent } from './review-page.component';

export const routes: Routes = [
  { path: '', component: DocumentsPageComponent },
  { path: 'documents/:id', component: ReviewPageComponent },
  { path: '**', redirectTo: '' },
];
