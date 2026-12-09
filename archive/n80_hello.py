import appuifw, e32
print "1. Python is running"
appuifw.query(u"Hello from the N80! Press OK", "query")
print "2. Popup OK"
try:
    import audio
    audio.say(u"hello Ryan")
    print "3. Speech OK"
except:
    import sys
    print "3. Speech failed:", sys.exc_info()[1]
print "Done."
