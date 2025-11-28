class HealthMonitorAgent:
    def __init__(self):
        # Critical emergency keywords (highest priority)
        self.critical_keywords = [
            "emergency", "emergency help", "immediate help", "urgent", "critical",
            "can't breathe", "difficulty breathing", "breathing problems", "shortness of breath",
            "chest pain", "heart attack", "stroke", "severe bleeding", "unconscious", 
            "not responding", "passing out", "collapsed", "severe pain"
        ]
        
        # High priority medical emergencies
        self.urgent_medical_keywords = [
            "severe pain", "intense pain", "sharp pain", "stabbing pain", "excruciating pain",
            "fall", "fell", "fallen", "accident", "injury", "hurt", "injured",
            "dizzy", "dizziness", "faint", "fainting", "lightheaded", "vertigo",
            "panic", "panic attack", "anxiety attack", "scared", "terrified", "frightened",
            "alone", "lonely", "isolated", "lost", "confused", "disoriented", 
            "can't move", "paralyzed", "numbness", "weakness", "fatigue"
        ]
        
        # Medium priority health concerns (common symptoms that should NOT trigger high distress)
        self.health_concern_keywords = [
            "worried", "concerned", "anxious", "nervous", "stressed", "overwhelmed",
            "tired", "exhausted", "weak", "lethargic", "nauseous", "nausea", 
            "migraine", "fever", "sick", "ill", "unwell", "not feeling well"
        ]
        
        # Emotional distress indicators
        self.emotional_keywords = [
            "depressed", "sad", "hopeless", "helpless", "suicidal", "want to die",
            "crying", "tears", "emotional", "upset", "angry", "frustrated"
        ]

    async def analyze(self, text: str) -> float:
        """Analyze text for distress level with improved scoring algorithm."""
        t = text.lower()
        
        # Check for critical emergency keywords (highest weight)
        critical_hits = sum(1 for k in self.critical_keywords if k in t)
        
        # Check for urgent medical keywords (high weight)
        urgent_medical_hits = sum(1 for k in self.urgent_medical_keywords if k in t)
        
        # Check for health concern keywords (medium weight)
        health_concern_hits = sum(1 for k in self.health_concern_keywords if k in t)
        
        # Check for emotional distress keywords (medium-high weight)
        emotional_hits = sum(1 for k in self.emotional_keywords if k in t)
        
        # Punctuation analysis
        exclam = text.count("!")
        question_marks = text.count("?")
        
        # Caps analysis (only count meaningful caps, not single letters)
        caps_words = [w for w in text.split() if len(w) >= 3 and w.isupper()]
        caps_count = len(caps_words)
        
        # Length analysis (very short or very long messages might indicate distress)
        word_count = len(text.split())
        length_factor = 0
        if word_count <= 2 and any(k in t for k in self.critical_keywords + self.urgent_medical_keywords):
            length_factor = 0.3  # Short urgent messages
        elif word_count > 50 and (exclam > 3 or caps_count > 2):
            length_factor = 0.2  # Long rambling with distress indicators
        
        # Repetition analysis (repeated words might indicate panic)
        words = text.lower().split()
        repetition_factor = 0
        if len(words) > 3:
            word_counts = {}
            for word in words:
                if len(word) > 2:  # Only count meaningful words
                    word_counts[word] = word_counts.get(word, 0) + 1
            max_repetition = max(word_counts.values()) if word_counts else 1
            if max_repetition >= 3:
                repetition_factor = 0.2
        
        # Calculate weighted score with improved categorization
        critical_score = critical_hits * 0.5      # Critical emergencies - highest impact
        urgent_medical_score = urgent_medical_hits * 0.3  # Medical emergencies - high impact
        emotional_score = emotional_hits * 0.25   # Emotional distress - medium-high impact
        health_concern_score = health_concern_hits * 0.15  # Health concerns - medium impact
        punctuation_score = (exclam * 0.05) + (question_marks * 0.02)
        caps_score = caps_count * 0.03
        
        # Combine all factors
        raw_score = (critical_score + urgent_medical_score + emotional_score + health_concern_score + 
                    punctuation_score + caps_score + length_factor + repetition_factor)
        
        # Normalize to 0-1 range with some smoothing
        score = max(0.0, min(1.0, raw_score))
        
        # Round to 2 decimal places for cleaner display
        return round(score, 2)


