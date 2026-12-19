/** Shared reactive-like client state for Fund MyFuture SPA. */
export const CATEGORIES = ["General", "OBC", "SC", "ST", "EWS", "Minority"];
export const GENDERS = ["Male", "Female", "Other"];
export const LEVELS = ["School", "Undergraduate", "Postgraduate", "Diploma", "PhD"];
export const INDIAN_STATES = [
  "Andhra Pradesh", "Arunachal Pradesh", "Assam", "Bihar", "Chhattisgarh", "Goa",
  "Gujarat", "Haryana", "Himachal Pradesh", "Jharkhand", "Karnataka", "Kerala",
  "Madhya Pradesh", "Maharashtra", "Manipur", "Meghalaya", "Mizoram", "Nagaland",
  "Odisha", "Punjab", "Rajasthan", "Sikkim", "Tamil Nadu", "Telangana", "Tripura",
  "Uttar Pradesh", "Uttarakhand", "West Bengal", "Andaman and Nicobar Islands",
  "Chandigarh", "Dadra and Nagar Haveli and Daman and Diu", "Delhi",
  "Jammu and Kashmir", "Ladakh", "Lakshadweep", "Puducherry",
];
export const DOCS = [
  "marksheet", "income_certificate", "caste_certificate", "id_proof",
  "bonafide_certificate", "disability_certificate", "photo", "other",
];
export const STATUSES = ["Submitted", "Under Review", "Approved", "Rejected", "Withdrawn"];
export const DOC_STATUSES = ["All", "Pending", "Verified", "Rejected"];
export const DEFAULT_PASSWORD_SPECIALS = "@#$%^&*!?_-";

export const state = {
  user: null,
  bookmarkSet: new Set(),
  unreadNotifs: 0,
  notifList: [],
  pendingVerifyEmail: "",
  lastRoute: "",
  schState: { q: "", sort: "score", eligibleOnly: false, savedOnly: false, closingSoon: false, minAmount: "" },
  adminAppState: { status: "Submitted", q: "", scholarship_id: "", sort: "score", page: 1 },
  adminDocState: { status: "All", doc_type: "", q: "", sort: "priority", page: 1 },
  adminSchState: { q: "", active: "all", sort: "newest", page: 1 },
  adminStuState: { q: "", sort: "newest", page: 1 },
  adminLogState: { q: "", action: "", role: "", from: "", to: "", page: 1 },
  adminReqState: { status: "Pending" },
  cachedAdminDocs: [],
  rejectPresets: [],
  pollTimer: null,
  currentModalClose: null,
  renderCurrent: () => {},
};
