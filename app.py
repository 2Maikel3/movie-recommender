import streamlit as st

from src.recommendation.adaptive_recommender import (
    AdaptiveRecommender,
)


# ============================================================
# PAGE CONFIGURATION
# ============================================================

st.set_page_config(
    page_title="Movie Recommender",
    page_icon="🎬",
    layout="wide",
)


# ============================================================
# LOAD MODEL
# ============================================================

@st.cache_resource
def load_recommender():

    return AdaptiveRecommender()


recommender = load_recommender()


# ============================================================
# HEADER
# ============================================================

st.title("🎬 Movie Recommender")

st.markdown(
    """
Find movies you'll love using either a movie you already like
or a natural-language description.
"""
)


# ============================================================
# MODE SELECTION
# ============================================================

mode = st.radio(
    "Recommendation mode",
    [
        "🎬 Similar movies",
        "🔎 Describe a movie",
    ],
    horizontal=True,
)


st.divider()


# ============================================================
# SIMILAR MOVIES
# ============================================================

if mode == "🎬 Similar movies":

    st.subheader(
        "Find movies similar to a movie"
    )

    movie_id = st.number_input(
        "TMDB Movie ID",
        min_value=1,
        value=157336,
        step=1,
    )

    top_k = st.slider(
        "Number of recommendations",
        min_value=1,
        max_value=20,
        value=5,
    )

    if st.button(
        "Recommend movies",
        type="primary",
    ):

        try:

            results = recommender.recommend(
                int(movie_id),
                top_k=top_k,
            )

            if not results:

                st.warning(
                    "No recommendations found."
                )

            else:

                st.subheader(
                    "Recommendations"
                )

                columns = st.columns(
                    min(len(results), 5)
                )

                for index, result in enumerate(
                    results
                ):

                    with columns[
                        index % len(columns)
                    ]:

                        st.markdown(
                            f"### {result.get('title', 'Unknown')}"
                        )

                        st.caption(
                            f"TMDB ID: "
                            f"{result['tmdb_id']}"
                        )

                        st.metric(
                            "Similarity",
                            f"{result.get('similarity', 0):.3f}",
                        )

        except ValueError as error:

            st.error(
                str(error)
            )


# ============================================================
# TEXT SEARCH
# ============================================================

else:

    st.subheader(
        "Describe the movie you're looking for"
    )

    query = st.text_area(
        "Movie description",
        placeholder=(
            "Example: science fiction movie "
            "about space survival"
        ),
        height=120,
    )

    top_k = st.slider(
        "Number of recommendations",
        min_value=1,
        max_value=20,
        value=5,
    )

    if st.button(
        "Find movies",
        type="primary",
    ):

        if not query.strip():

            st.warning(
                "Please enter a description."
            )

        else:

            try:

                results = (
                    recommender.recommend_from_text(
                        query,
                        top_k=top_k,
                    )
                )

                if not results:

                    st.warning(
                        "No recommendations found."
                    )

                else:

                    st.subheader(
                        "Recommendations"
                    )

                    columns = st.columns(
                        min(len(results), 5)
                    )

                    for index, result in enumerate(
                        results
                    ):

                        with columns[
                            index % len(columns)
                        ]:

                            st.markdown(
                                f"### "
                                f"{result.get('title', 'Unknown')}"
                            )

                            st.caption(
                                f"TMDB ID: "
                                f"{result['tmdb_id']}"
                            )

                            st.metric(
                                "Similarity",
                                f"{result.get('similarity', 0):.3f}",
                            )
            
            except ValueError as error:

                st.error(
                    str(error)
                )