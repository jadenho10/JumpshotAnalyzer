/**
 * CoachingPanel — slide-up panel showing all coaching tips from the server.
 */

import React from "react";
import { ScrollView, StyleSheet, Text, View } from "react-native";
import { AnalysisFrame } from "../utils/types";

interface Props {
  result: AnalysisFrame | null;
}

export default function CoachingPanel({ result }: Props) {
  if (!result) return null;

  const tips: string[] = [];

  if (result.arc?.coaching_tip) tips.push(`Arc: ${result.arc.coaching_tip}`);
  if (result.shot?.coaching_tip) tips.push(`Shot: ${result.shot.coaching_tip}`);
  result.pose?.coaching_tips.forEach((t) => tips.push(`Form: ${t}`));

  if (tips.length === 0) return null;

  return (
    <View style={styles.container}>
      <Text style={styles.header}>Coaching Tips</Text>
      <ScrollView showsVerticalScrollIndicator={false}>
        {tips.map((tip, i) => (
          <View key={i} style={styles.tipRow}>
            <Text style={styles.bullet}>›</Text>
            <Text style={styles.tipText}>{tip}</Text>
          </View>
        ))}
      </ScrollView>
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    backgroundColor: "rgba(15,23,42,0.92)",
    borderTopLeftRadius: 18,
    borderTopRightRadius: 18,
    paddingHorizontal: 18,
    paddingVertical: 14,
    maxHeight: 220,
  },
  header: {
    color: "#f8fafc",
    fontSize: 15,
    fontWeight: "700",
    marginBottom: 8,
  },
  tipRow: {
    flexDirection: "row",
    gap: 6,
    marginBottom: 6,
  },
  bullet: {
    color: "#f97316",
    fontSize: 16,
    lineHeight: 20,
  },
  tipText: {
    color: "#cbd5e1",
    fontSize: 13,
    lineHeight: 20,
    flex: 1,
  },
});
