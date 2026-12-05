import React, { useMemo } from 'react';
import { ActivityIndicator, View } from 'react-native';
import { useLocalSearchParams, useRouter } from 'expo-router';
import { QuizEnginePlayer } from '../../components/QuizEnginePlayer';
import { useQuizDashboard } from '../../lib/quizStore';

export default function QuizSessionScreen() {
  const router = useRouter();
  const params = useLocalSearchParams<{ quizId?: string; mode?: string; topic?: string; limit?: string }>();
  const limit = Math.max(1, Number(params.limit ?? 20) || 20);
  const dash = useQuizDashboard(limit);

  const { title, sessionQuestions, quizzesById } = useMemo(() => {
    if (!dash) {
      return { title: 'Quiz Session', sessionQuestions: [], quizzesById: {} };
    }
    const qMap = Object.fromEntries(dash.quizzes.map(qz => [qz.id, qz]));
    const byId = Object.fromEntries(dash.questions.map(q => [q.id, q]));

    if (params.quizId) {
      const target = qMap[params.quizId];
      return {
        title: target?.title ?? 'Quiz',
        sessionQuestions: dash.questions.filter(q => q.quiz_id === params.quizId),
        quizzesById: qMap,
      };
    }

    if (params.topic) {
      const topicName = params.topic.trim().toLowerCase();
      return {
        title: `Drill: ${params.topic}`,
        sessionQuestions: dash.questions.filter(q => q.topic.trim().toLowerCase() === topicName),
        quizzesById: qMap,
      };
    }

    const queued = dash.dailyQueue
      .map(item => byId[item.question_id])
      .filter((q): q is NonNullable<typeof q> => Boolean(q));
    return {
      title: `Daily FSRS Queue (${queued.length})`,
      sessionQuestions: queued,
      quizzesById: qMap,
    };
  }, [dash, params.quizId, params.topic]);

  if (!dash) {
    return (
      <View style={{ flex: 1, justifyContent: 'center', alignItems: 'center' }}>
        <ActivityIndicator />
      </View>
    );
  }

  return (
    <QuizEnginePlayer
      title={title}
      questions={sessionQuestions}
      quizzesById={quizzesById}
      onDone={() => router.back()}
    />
  );
}
