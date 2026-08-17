from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity


def calculate_similarity(text1, text2):

    vectorizer = TfidfVectorizer()

    vectors = vectorizer.fit_transform([text1, text2])

    similarity = cosine_similarity(
        vectors[0],
        vectors[1]
    )[0][0]

    score = round(similarity * 100, 2)

    return score


def get_match_status(score):

    if score >= 70:
        return "Strong Match"

    elif score >= 50:
        return "Possible Match"

    else:
        return "Low Match"


# =====================================================
# AI TEST
# =====================================================

if __name__ == "__main__":

    lost_item = "Black Samsung phone lost near college library"

    found_item = "Black Samsung mobile found near college library"

    score = calculate_similarity(
        lost_item,
        found_item
    )

    status = get_match_status(score)

    print("AI Match Score:", score, "%")
    print("Status:", status)
