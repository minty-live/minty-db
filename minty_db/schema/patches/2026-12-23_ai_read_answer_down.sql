-- The way back from 2026-12-23_ai_read_answer.sql. ai_read_answer holds what the AI read and what
-- people saved, kept only to compare the two (no money or audit fact), so it does not refuse while
-- rows exist; the comparison data is lost.

DROP TABLE ai_read_answer;
