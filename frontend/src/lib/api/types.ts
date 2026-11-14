/** Convenient names for the API's response shapes, generated from the backend's OpenAPI. */
import type { components } from "./schema";

type S = components["schemas"];

export type AskRequest = S["AskRequest"];
export type AskResponse = S["AskResponse"];
export type Citation = S["Citation"];
export type AskConflict = S["Conflict"];
export type AnswerSegment = S["AnswerSegment"];
export type Clarification = S["Clarification"];
export type Confidence = S["Confidence"];
export type Timings = S["Timings"];
export type Status = AskResponse["status"];

export type Overview = S["Overview"];
export type SourceQuality = S["SourceQuality"];
export type DocumentSummary = S["DocumentSummary"];
export type DocumentDetail = S["DocumentDetail"];
export type DocumentClaim = S["DocumentClaim"];
export type Passage = S["Passage"];
export type FactSummary = S["FactSummary"];
export type FactDetail = S["FactDetail"];
export type FactClaim = S["FactClaim"];
export type Relation = S["Relation"];
export type ChangeEvent = S["ChangeEvent"];
export type ConflictRow = S["ConflictRow"];
export type Changes = S["Changes"];
export type Reliability = S["Reliability"];
export type ReliabilityRow = S["ReliabilityRow"];
export type Activity = S["Activity"];
export type ModelProfile = S["ModelProfile"];
export type ModelStatus = S["ModelStatus"];
export type EvaluationRun = S["EvaluationRun"];
export type EvaluationDetail = S["EvaluationDetail"];
export type EvaluationResponses = S["EvaluationResponses"];
export type EvaluationReport = S["EvaluationReport"];
export type EvaluationCalibration = S["EvaluationCalibration"];
export type EvaluationRetrieval = S["EvaluationRetrieval"];
export type Conversation = S["Conversation"];
export type Turn = S["Turn"];
export type Ready = S["Ready"];
export type ErrorEnvelope = S["ErrorEnvelope"];
