import { useReducer, useCallback } from "react";

const initialState = {
  status:         "loading",      // loading | waiting_for_answer | processing | complete
  currentQuestion: null,
  questionNumber: 0,
  maxQuestions:   12,
  role:           "",
  metrics: {
    eye_contact_score: 0,
    confidence_index:  0,
    composure_index:   0,
    pace_wpm:          0,
    filler_rate:       0,
    history:           [],
  },
  history:    [],
  report:     null,
};

function reducer(state, action) {
  switch (action.type) {
    case "SET_QUESTION":
      return {
        ...state,
        status:          "waiting_for_answer",
        currentQuestion: action.payload,
        questionNumber:  state.questionNumber + 1,
      };

    case "PROCESSING":
      return { ...state, status: "processing" };

    case "ANSWER_PROCESSED": {
      const { turn, next_question } = action.payload;
      const newHistory = [...state.history, turn];
      const confidenceHistory = newHistory.map((t, i) => ({
        q:          i + 1,
        confidence: t.asr_metrics?.confidence_index ?? 0,
      }));
      return {
        ...state,
        status:          next_question ? "waiting_for_answer" : "processing",
        currentQuestion: next_question || state.currentQuestion,
        questionNumber:  next_question ? state.questionNumber + 1 : state.questionNumber,
        history:         newHistory,
        metrics: {
          ...state.metrics,
          history: confidenceHistory,
        },
      };
    }

    case "UPDATE_METRICS":
      return {
        ...state,
        metrics: {
          ...state.metrics,
          eye_contact_score: action.payload.eye_contact_score ?? state.metrics.eye_contact_score,
          composure_index:   action.payload.composure_index   ?? state.metrics.composure_index,
          // ASR metrics come via answer_processed
        },
      };

    case "UPDATE_ASR":
      return {
        ...state,
        metrics: {
          ...state.metrics,
          confidence_index: action.payload.confidence_index ?? state.metrics.confidence_index,
          pace_wpm:         action.payload.pace_wpm         ?? state.metrics.pace_wpm,
          filler_rate:      action.payload.filler_rate      ?? state.metrics.filler_rate,
        },
      };

    case "COMPLETE":
      return { ...state, status: "complete", report: action.payload };

    default:
      return state;
  }
}

export function useInterview(sessionId) {
  const [state, dispatch] = useReducer(reducer, initialState);

  return {
    state,
    currentQuestion: state.currentQuestion,
    metrics:         state.metrics,
    dispatch,
  };
}
