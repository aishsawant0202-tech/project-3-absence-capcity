/**
 * Doctor's notes (eAU) for sick leave (Member 2, US-E11).
 * Employee: uploads the note. Team Lead: sees only the status. HR Admin: opens the file and confirms.
 */
import { ApiError, apiRequest, getToken } from "./client";
import type { MedicalCertificateItem } from "./entitlementAdmin";

export interface DoctorNoteStatus {
  absenceRequestId: number;
  needed: boolean;
  fileUploaded: boolean;
  received: boolean; // confirmed by HR Admin
}

export const ALLOWED_NOTE_TYPES = ["application/pdf", "image/jpeg", "image/png"];
export const MAX_NOTE_BYTES = 5 * 1024 * 1024;

/** My absences that need a doctor's note. */
export function listMyDoctorNotes(): Promise<MedicalCertificateItem[]> {
  return apiRequest<MedicalCertificateItem[]>("GET", "/api/v1/medical-certificates/my");
}

/** Status only (Team Lead, employee, HR Admin). */
export function getDoctorNoteStatus(absenceRequestId: number): Promise<DoctorNoteStatus> {
  return apiRequest<DoctorNoteStatus>("GET", `/api/v1/medical-certificates/${absenceRequestId}/status`);
}

function toBase64(file: File): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result).split(",")[1] ?? "");
    reader.onerror = () => reject(new Error("The file could not be read."));
    reader.readAsDataURL(file); // "data:application/pdf;base64,AAAA..."
  });
}

/** The employee uploads the note (PDF, JPG or PNG, max 5 MB). */
export async function uploadDoctorNote(absenceRequestId: number, file: File): Promise<MedicalCertificateItem> {
  if (!ALLOWED_NOTE_TYPES.includes(file.type)) {
    throw new ApiError(400, "INVALID_FILE", "Only PDF, JPG or PNG files are allowed.");
  }
  if (file.size > MAX_NOTE_BYTES) {
    throw new ApiError(400, "INVALID_FILE", "The file is larger than 5 MB.");
  }
  return apiRequest<MedicalCertificateItem>("POST", `/api/v1/medical-certificates/${absenceRequestId}/file`, {
    fileName: file.name,
    contentType: file.type,
    dataBase64: await toBase64(file),
  });
}

/** HR Admin (or the employee) opens the uploaded note in a new tab. */
export async function openDoctorNote(absenceRequestId: number): Promise<void> {
  const token = getToken();
  const res = await fetch(`/api/v1/medical-certificates/${absenceRequestId}/file`, {
    headers: token ? { Authorization: `Bearer ${token}` } : {},
  });
  if (!res.ok) {
    throw new ApiError(res.status, "DOWNLOAD_FAILED", "The doctor's note could not be opened.");
  }
  const url = URL.createObjectURL(await res.blob());
  window.open(url, "_blank");
  setTimeout(() => URL.revokeObjectURL(url), 60_000);
}
