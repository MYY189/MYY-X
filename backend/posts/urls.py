from django.urls import path

from . import bookmarks, discover, progress, search, uploads, views

urlpatterns = [
    path("feed/", views.FeedView.as_view()),
    path("feed/local/", views.LocalFeedView.as_view()),
    path("feed/polls/", views.PollFeedView.as_view()),
    path("search/", search.SearchView.as_view()),
    path("trending/", discover.TrendingView.as_view()),
    path("suggestions/", discover.SuggestionsView.as_view()),
    path("hashtags/suggest/", discover.HashtagSuggestView.as_view()),
    path("hashtags/<str:tag>/", views.HashtagView.as_view()),
    path("uploads/", uploads.MediaUploadView.as_view()),
    path("posts/", views.PostListCreateView.as_view()),
    path("posts/<str:pk>/", views.PostDetailView.as_view()),
    path("posts/<str:pk>/history/", views.PostHistoryView.as_view()),
    path("posts/<str:pk>/replies/", views.ReplyListView.as_view()),
    path("posts/<str:pk>/like/", views.LikeView.as_view()),
    path("posts/<str:pk>/repost/", views.RepostView.as_view()),
    path("posts/<str:pk>/vote/", views.VoteView.as_view()),
    path("posts/<str:pk>/bookmark/", bookmarks.BookmarkToggleView.as_view()),
    path("bookmarks/", bookmarks.BookmarkListView.as_view()),
    path("bookmark-folders/", bookmarks.FolderListCreateView.as_view()),
    path("bookmark-folders/<str:pk>/", bookmarks.FolderDetailView.as_view()),
    path("users/<str:username>/progress/", progress.ProgressView.as_view()),
]
