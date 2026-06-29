from youtube_transcript_api import YouTubeTranscriptApi

video_id = "dQw4w9WgXcQ"  # replace with any video id
transcript = YouTubeTranscriptApi.get_transcript(video_id)

print(transcript[:5])